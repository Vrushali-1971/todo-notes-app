# AWS VPC & EKS Infrastructure Provisioning with Terraform (`todo-notes-app`)

After containerizing the `todo-notes-app` and automating image builds, `kubeconform` validation, and `Trivy` vulnerability scans with GitHub Actions, I provisioned production-grade AWS infrastructure using **Terraform (HCL)**. Defining the network and Kubernetes cluster declaratively eliminates manual console setup and prevents configuration drift.

---

## Architecture Overview

* **Region:** `us-west-2` (Oregon)
* **Cluster Name:** `todo-notes-cluster` (Kubernetes `v1.35`)
* **Networking:** Custom VPC (`todo-notes-cluster-vpc`, `10.0.0.0/16`) spanning multiple Availability Zones (`us-west-2a`, `us-west-2b`) with public and private subnets, an Internet Gateway, and a NAT Gateway.
* **Compute:** Managed Node Group (`app_nodes`) running 2x `t3.medium` instances (Amazon Linux 2023) inside private subnets.
* **Persistent Storage:** `aws-ebs-csi-driver` EKS add-on paired with a default `gp3` `StorageClass` dynamically provisioning a `1Gi` EBS volume (`ReadWriteOnce`) for the MySQL `StatefulSet`.
* **Networking / Ingress:** `web-service` configured as `type: LoadBalancer` on port `5000`, provisioning an AWS Classic/Network Load Balancer (`*.us-west-2.elb.amazonaws.com`).

## Infrastructure Architecture

```mermaid
flowchart TB
    subgraph Local["Local / Bastion Environment"]
        direction LR
        TF["Terraform CLI<br/>(vpc.tf, eks.tf, variable.tf)"]
        AWSCLI["AWS CLI<br/>(aws eks update-kubeconfig)"]
        KCTL["kubectl<br/>(kubectl apply -f k8s/)"]
    end

    TF -->|"1. Provisions Infra"| AWSCloud
    AWSCLI -.->|"2. Configures ~/.kube/config"| KCTL
    KCTL -->|"3. Deploys Manifests"| EKS_CP

    subgraph AWSCloud["AWS Cloud (us-west-2)"]
        IAM["IAM Roles & Policies<br/>(Cluster, Node & EBS CSI Roles)"]

        subgraph VPC["Custom VPC (10.0.0.0/16)"]
            direction TB
            IGW["Internet Gateway"]

            subgraph PubSub["Public Subnets (2 AZs: 10.0.101.0/24, 10.0.102.0/24)"]
                direction LR
                NAT["Single NAT Gateway"]
                ELB["AWS LoadBalancer<br/>(web-service :5000)"]
            end

            subgraph PrivSub["Private Subnets (2 AZs: 10.0.1.0/24, 10.0.2.0/24)"]
                direction LR
                Nodes["Managed Node Group<br/>(2x t3.medium EC2 Nodes)"]
                EBS["AWS EBS Volume (gp3)<br/>(MySQL PVC)"]
            end

            IGW <--> NAT
            IGW <--> ELB
            NAT -.->|"Outbound Internet"| Nodes
            ELB -->|"Routes Traffic"| Nodes
            Nodes <-->|"EBS CSI Driver"| EBS
        end

        EKS_CP["Amazon EKS Control Plane<br/>(Managed API Server & etcd)"]

        IAM -.->|"Permissions"| EKS_CP
        IAM -.->|"Permissions"| Nodes
        EKS_CP <-->|"Control & Kubelet"| Nodes
    end
```
## Project File Structure

### `providers.tf`
Configures the AWS Terraform provider, target AWS region, and authentication credentials so Terraform can interact with AWS APIs.

- [providers.tf](../terraform/providers.tf)

### `vpc.tf`
Provisions an isolated network for the EKS cluster, worker nodes, and load balancers using the official **`terraform-aws-modules/vpc/aws`** module:
* **VPC CIDR (`10.0.0.0/16`):** Defines the private IP address space for the cluster network.
* **Multi-AZ Architecture (2 Availability Zones):** Distributes resources across two AZs for high availability so the application stays online even if one data center experiences an outage.
* **Public Subnets:** Host internet-facing resources such as external LoadBalancers, tagged with `kubernetes.io/role/elb = 1` for Kubernetes service discovery.
* **Private Subnets:** Isolate EKS worker nodes and databases from direct public internet exposure, tagged with `kubernetes.io/role/internal-elb = 1`.
* **Single NAT Gateway (`single_nat_gateway = true`):** Enables outbound internet access from private subnets (for pulling container images and OS updates) while using one NAT gateway instead of two to minimize AWS hourly costs.
* **DNS Support (`enable_dns_support = true`):** Enables internal AWS DNS resolution so services and nodes can resolve hostnames to IP addresses.

- [vpc.tf](../terraform/vpc.tf)

### `eks.tf`
Provisions a managed Amazon EKS cluster using **`terraform-aws-modules/eks/aws`**. Unlike a single-node local cluster (`kind`), EKS distributes the control plane across multiple Availability Zones and scales worker nodes automatically:
* **API Server Access (`endpoint_public_access = true`):** Exposes the Kubernetes API endpoint so `kubectl` can manage the cluster remotely.
* **Cluster Creator Permissions (`enable_cluster_creator_admin_permissions = true`):** Grants the Terraform creator IAM identity immediate `cluster-admin` permissions on the cluster.
* **EKS Managed Node Groups:** Provisions EC2 worker nodes inside the private subnets with IAM roles allowing nodes to register with the cluster and pull images.
* **IMDSv2 Node Security (`http_endpoint = "enabled"`, `http_tokens = "required"`, `http_put_response_hop_limit = 2`):** Enforces session-authenticated EC2 Instance Metadata Service v2 while allowing pods inside worker nodes (2 network hops) to retrieve IAM credentials securely.
* **Core Cluster Add-ons:**
  * **`coredns`:** Provides internal cluster DNS service discovery for pods and services.
  * **`kube-proxy`:** Maintains node-level network rules so Kubernetes Services route traffic reliably across pods.
  * **`vpc-cni`:** Assigns native AWS VPC IP addresses directly to Kubernetes pods.
  * **`eks-pod-identity-agent`:** Allows Kubernetes pods to assume AWS IAM roles securely without static credentials.
  * **`aws-ebs-csi-driver`:** Enables dynamic provisioning of persistent AWS EBS volumes for StatefulSets (such as MySQL) so data survives pod restarts.

- [eks.tf](../terraform/eks.tf)

### `variables.tf`
Centralizes configurable parameters (region, cluster name, CIDR blocks, node instance types) so environments can be updated cleanly without modifying core infrastructure files.

- [variables.tf](../terraform/variables.tf)

### `outputs.tf`
Prints essential post-deployment values—such as the EKS cluster name, cluster endpoint, and VPC ID—to the terminal for quick `kubectl` configuration and verification.

- [outputs.tf](../terraform/outputs.tf)

---

## Kubernetes Manifest Changes (`~/todo-notes-app/k8s/`)

To transition from local `kind` + Envoy Gateway to AWS EKS, two manifest updates were applied:

### 1. Added `k8s/storageclass.yaml`

Created a default `gp3` `StorageClass` backed by the AWS EBS CSI driver so the MySQL `StatefulSet` `volumeClaimTemplates` dynamically provisions fast `gp3` block storage instead of legacy `gp2`:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: gp3
  annotations:
    storageclass.kubernetes.io/is-default-class: "true"
provisioner: ebs.csi.aws.com
volumeBindingMode: WaitForFirstConsumer
parameters:
  type: gp3
```

### 2. Updated `k8s/web.yaml` (`web-service`)

Changed `web-service` from `ClusterIP` (previously routed through local Gateway API) to `LoadBalancer` to expose the frontend directly via AWS ELB on port `5000`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-service
spec:
  type: LoadBalancer
  selector:
    app: web
  ports:
    - port: 5000
      targetPort: 5000
```

*(Note: Local `kind` files `gateway.yaml` and `kind-config.yaml` were kept in the repo for local testing and skipped on EKS.)*

---

## Errors Encountered & How They Were Resolved

| Stage | Issue / Error Encountered | Root Cause | Resolution |
| :--- | :--- | :--- | :--- |
| **EBS Volume Provisioning** | `ebs-csi-controller` pods failed to authenticate with AWS EC2 APIs (`EC2MetadataError` / IMDS timeout), leaving the MySQL PVC in `Pending` state. | Containerized pods add an extra network hop when querying EC2 Instance Metadata Service (IMDSv2), hitting the default hop limit of `1`. | Updated the node group configuration in `terraform/eks.tf` to set `http_put_response_hop_limit = 2` (and attached `AmazonEBSCSIDriverPolicy`), then re-applied Terraform. |
| **Teardown Hang on PVC** | `kubectl delete pvc --all` hung indefinitely on `persistentvolumeclaim "mysql-storage-mysql-statefulset-0" deleted`. | Kubernetes `kubernetes.io/pvc-protection` finalizer prevents deleting a PVC while `mysql-statefulset-0` is still running and mounting the volume. | Cancelled with `Ctrl + C` and ran `kubectl delete -f ~/todo-notes-app/k8s/` to delete the `StatefulSet` and `Deployment` first, releasing the volume cleanly. |
| **Harmless Manifest Delete Warnings** | `kubectl delete -f ~/todo-notes-app/k8s/` returned `NotFound` for `web-service` and `no matches for kind "EnvoyProxy" / "Cluster"`. | `web-service` was already deleted in the prior command, and `gateway.yaml` / `kind-config.yaml` were local `kind` manifests not installed on EKS. | Verified `kubectl get pods,pvc,pv,svc` showed `No resources found` (and confirmed `vol-0514329e77ff5f083` was deleted in AWS EC2 Console) before running `terraform destroy`. |

---

## End-to-End Verification & Persistence Proof

1. **Cluster & CSI Driver Readiness:**
   * `kubectl get nodes -o wide` confirmed both `t3.medium` nodes (`10.0.1.118`, `10.0.2.164`) were `Ready` on `v1.35.12-eks-8332631`.
   * `kubectl get pods -n kube-system -l app.kubernetes.io/name=aws-ebs-csi-driver` confirmed `ebs-csi-controller` (`6/6`) and `ebs-csi-node` (`3/3`) were `Running`.

![EKS nodes and EBS CSI driver pods ready](./screenshots/verification-1.jpg)

2. **Dynamic Storage & LoadBalancer:**
   * `kubectl get sc,pvc,pv,pods,svc,hpa` confirmed `gp3 (default)`, `Bound` PVC `mysql-storage-mysql-statefulset-0` (`1Gi`), `mysql-statefulset-0` (`1/1`), two `web-deployment` replicas (`1/1`), HPA (`2`–`5` replicas), and `web-service` external endpoint `a21cb47af930a424983c79ec1bd2efab-1154298931.us-west-2.elb.amazonaws.com:5000`.

![StorageClass, PVC, pods, HPA, and LoadBalancer service verification](./screenshots/verification-2.jpg)

3. **StatefulSet EBS Persistence Test:**
   * Added test notes in the browser via the Elastic Load Balancer URL.
   
   ![Add test notes](./screenshots/add-notes.jpg)
 
   * Executed `kubectl delete pod mysql-statefulset-0` to simulate a database crash.
   * Watched Kubernetes recreate `mysql-statefulset-0` (`1/1 Running`) and re-attach `pvc-32670dc5-e563-466b-9682-f824870aba0f`.
   
   ![Deletion and recreation of mysql-statefulset-0 pod](./screenshots/mysql-0-pod-deletion.jpg)
  
   * Refreshed the browser UI and verified all saved todo notes persisted intact.
  
   ![Verification of data persisted on UI](./screenshots/data-persisted.jpg)

4. **EKS cluster, VPC, Instances, Volumes verification on AWS console**

  ![EKS cluster](./screenshots/eks-cluster.jpg)

  ![Instances](./screenshots/instances.jpg)

  ![VPC](./screenshots/vpc.jpg)
 
  ![Volumes](./screenshots/volumes.jpg)

---

## Clean Teardown Procedure (Cost Prevention)

To prevent orphaned AWS Load Balancers, EBS volumes, or Elastic IPs from blocking VPC deletion or incurring charges, teardown was executed in strict dependency order:

```bash
# 1. Delete Kubernetes LoadBalancer Service & Application Workloads first
kubectl delete svc web-service
kubectl delete -f ~/todo-notes-app/k8s/

# 2. Confirm PersistentVolume and underlying 1Gi EBS volume were released/deleted
kubectl get pods,pvc,pv,svc

# 3. Destroy all 58 Terraform-managed AWS resources (EKS, Node Group, NAT GW, VPC)
cd ~/todo-notes-app/terraform
terraform destroy
```

* **Result:** `Destroy complete! Resources: 58 destroyed.` Verified in AWS Console (`us-west-2`) that the EKS cluster, EC2 worker nodes, `1 GiB` EBS volume, Load Balancer, VPC, and Elastic IPs were completely removed.
