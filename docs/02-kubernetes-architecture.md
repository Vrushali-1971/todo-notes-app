# Kubernetes Architecture & Production Deployment

## Overview

Migrated `todo-notes-app` from single-host Docker Compose to a self-healing, autoscaling Kubernetes cluster (`kind`) featuring stateful MySQL storage, init-container dependency checks, Gateway API ingress routing, and CPU-based Horizontal Pod Autoscaling.

- **Manifests Directory:** [k8s/](../k8s)

**Prerequisites:**
- `kind` (Kubernetes in Docker)
- `kubectl` CLI tool
- Envoy Gateway controller & Kubernetes `metrics-server` installed in the cluster

---

## Cluster Architecture & Resource Breakdown

### 1. Deployment & Service (Web Tier)

- **Manifest:** [web.yaml](../k8s/web.yaml)

**Architectural Purpose:**
- **Deployment (`web-deployment`):** Manages stateless Flask/Gunicorn application pods, maintains the desired baseline replica count (`2` replicas), and performs zero-         downtime rolling updates by waiting for new pods to become `Ready` before terminating old ones.

- **Service (`web-service`):** Provides a stable internal network endpoint in front of dynamic pod IPs. Originally exposed via `NodePort` (`30080`) for initial testing, 
   then transitioned to **`ClusterIP`** once Gateway API was introduced so all external traffic routes exclusively through the Gateway proxy.

**How They Connect:**
- `web-deployment` defines pod labels (`app: web`) inside `spec.template.metadata.labels`.
- `web-service` uses a matching `selector` (`app: web`) to target those pods and forward incoming traffic to container port `5000`.

---

### 2. ConfigMap & Secret (Configuration & Credentials)

**Architectural Purpose:**
- **ConfigMap (`todo-config`):** Externalizes non-sensitive application and database configuration from container images, holding both runtime key-value settings 
   (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`) and the database bootstrap script (`init.sql`).

- **Secret:** Stores sensitive credentials (`MYSQL_ROOT_PASSWORD`, `DB_PASSWORD`, `FLASK_SECRET_KEY`) directly in the cluster (excluded from GitHub) to keep secrets out of 
   version control.

- **Namespace Choice (`default`):** Deployed in the `default` namespace to keep iteration simple in a dedicated single-project, single-engineer cluster (in multi-team 
  production environments, isolated namespaces with RBAC and `ResourceQuota` policies would be enforced).

**How They Connect:**
- **ConfigMap (Environment Variables) → Web & MySQL Pods:** Injected into container environments via `envFrom.configMapRef` (or `valueFrom.configMapKeyRef`), supplying `DB_HOST="db"`, `DB_PORT="3306"`, `DB_NAME="todo_notes"`, and `DB_USER="todo_user"` at container startup.
- **ConfigMap (Volume Mount) → MySQL Pod:** Defined under `spec.volumes` (`configMap.name: todo-config`) in `mysql-statefulset.yaml` and mounted into `/docker-entrypoint-initdb.d/init.sql` via `volumeMounts` with `subPath: init.sql` to initialize the schema on first boot.

- **Secret → Web & MySQL Pods:** Referenced inside container `env` blocks using `valueFrom.secretKeyRef`, injecting credentials as environment variables at container startup.

---

### 3. Resource Management, Init Containers & Health Probes

**Architectural Purpose:**
- **Resource `requests` & `limits`:**
  - **`requests`:** Tells the Kubernetes scheduler the minimum CPU and memory to reserve on a 
       node before scheduling the pod (and provides the baseline denominator for HPA 
       CPU percentage calculations).
  - **`limits`:** Caps the maximum CPU and memory a container can consume so a runaway process 
       cannot starve other workloads or crash the node.

- **Init Container:** Pauses the main application container's startup until the MySQL database 
    service becomes reachable on port `3306`, preventing crash loops on boot due to missing database connectivity.

- **Readiness Probe (`/health`):** Verifies whether the Flask app and its database connection are ready to serve user requests.

- **Liveness Probe (`/health`):** Continuously checks whether the running container is still responsive and healthy.

**How They Connect:**
- **Resources → Scheduler & Kubelet:** The scheduler uses `requests` to place pods on nodes with sufficient capacity; the kubelet enforces `limits` at runtime (terminating 
    containers with `OOMKilled` if memory limits are exceeded).

- **Init Container → Main App Container:** Uses a lightweight `busybox:1.36` container (`wait-for-db`) running an `until nc -z db 3306` TCP check loop before the main `app` 
    container starts; only after port `3306` on the `db` headless service responds and the init container exits `0` does Kubernetes start Gunicorn.

- **Readiness Probe → Service Endpoints:** Controls the pod's `Ready` condition. When `/health` fails, `web-service` removes the pod's IP from its active endpoints so 
    traffic is withheld; once it passes, the IP is added back.

- **Liveness Probe → Kubelet:** Reports directly to the kubelet—if `/health` fails repeatedly, the kubelet kills and restarts the container automatically.

---

### 4. StatefulSet & Headless Service (Database Tier)

- **Manifest:** [mysql-statefulset.yaml](../k8s/mysql-statefulset.yaml)
- **Manifest:** [db-service.yaml](../k8s/db-service.yaml)

**Architectural Purpose:**
- **Why Replace Deployment for MySQL:** A standard `Deployment` treats pods as interchangeable and shares a single volume across replicas, which risks data corruption if 
   multiple database pods write concurrently.

- **StatefulSet (`mysql-statefulset`):** Manages stateful pods by assigning each pod a predictable, sticky network identity (`mysql-statefulset-0`) and enforcing ordered 
    creation and reverse-order termination.

- **`volumeClaimTemplates`:** Automatically provisions a dedicated PersistentVolumeClaim (`mysql-storage-mysql-statefulset-0`) for each stateful pod so database records 
     survive pod deletions and restarts.

- **Headless Service (`db`, `clusterIP: None`):** Disables virtual IP load balancing and registers direct DNS records for individual stateful pods.

**How They Connect:**
- **StatefulSet → PVC → PV → Pod:** `volumeClaimTemplates` dynamically generates a PVC named `<template-name>-<pod-name>` (`mysql-storage-mysql-statefulset-0`), binds it to a dynamically provisioned PersistentVolume (PV) on disk, and mounts it to `/var/lib/mysql` inside `mysql-statefulset-0`.

- **Web Pods → Headless Service → MySQL Pod:** `web-deployment` sets `DB_HOST=db`. Because `db` has `clusterIP: None` and `selector: app=mysql`, CoreDNS resolves `db` directly to `mysql-statefulset-0`'s pod IP (and full FQDN `mysql-statefulset-0.db.default.svc.cluster.local`) on port `3306`.

---

### 5. Ingress Routing via Gateway API (Envoy Proxy)

- **Manifest:** [gateway.yaml](../k8s/gateway.yaml)

**Architectural Purpose:**
- **Single Controlled Entry Point:** Replaced direct `NodePort` exposure with the Kubernetes **Gateway API** backed by **Envoy Proxy** (`GatewayClass`) so all external HTTP traffic enters through one governed proxy layer rather than exposed node ports (`30000–32767`).
- **Role-Oriented Separation:** Separates infrastructure-level listener configuration (`Gateway`) from application-level routing rules (`HTTPRoute`).

**How They Connect:**
- **`GatewayClass` → `Gateway`:** `Gateway` references the Envoy Proxy `GatewayClass` and opens an HTTP listener (port `80`).
- **`Gateway` → `HTTPRoute` → `web-service`:** `HTTPRoute` attaches to the `Gateway` via `parentRefs` and forwards matching HTTP paths (`/`) to the internal `ClusterIP` service (`web-service`) on port `5000`.

---

### 6. Autoscaling (`metrics-server` & `HorizontalPodAutoscaler`)

- **Manifest:** [hpa.yaml](../k8s/hpa.yaml)

**Architectural Purpose:**
- **`metrics-server`:** Collects real-time CPU and memory telemetry from kubelets across cluster nodes and exposes it via the Kubernetes Metrics API (`metrics.k8s.io`).
- **HorizontalPodAutoscaler (`HPA`):** Automatically scales the number of `web-deployment` pods up or down based on average CPU utilization percentage, maintaining responsiveness during traffic spikes and conserving resources during idle periods.

**How They Connect:**
- **`metrics-server` → `HPA` → `web-deployment`:** `HPA` queries `metrics-server` every 15 seconds, compares current pod CPU usage against the `resources.requests.cpu` target percentage defined in `web.yaml`, and adjusts `web-deployment`'s replica count between the configured `minReplicas` and `maxReplicas`.

---

### Deployment & Verification

Deploy all Kubernetes manifests in the `k8s/` directory:

```bash
kubectl apply -f k8s/
```

### Verification

- **Cluster Workloads, Services & PVC (`kubectl get all,pvc`):**
  ![K8s Workloads and Storage](./screenshots/k8s-workloads.jpg)

- **Init Container Dependency Check (`kubectl logs -l app=web -c wait-for-db`):**
  ![Init Container Verification](./screenshots/k8s-init-container.jpg)

- **Metrics Server & Baseline HPA (`kubectl top pods` & `kubectl get hpa`):**
  ![Metrics Server and HPA](./screenshots/k8s-metrics-hpa.jpg)

- **HPA Load Test & Scale-Out (`kubectl get hpa -w`):**
  ![HPA Load Test Scaling](./screenshots/k8s-hpa-load-test.jpg)

- **Gateway API & HTTPRoute Status (`kubectl get gateway,httproute`):**
  ![Gateway and HTTPRoute](./screenshots/k8s-gateway.jpg)

---
