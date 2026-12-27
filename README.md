# todo-notes-app — End-to-End DevOps Implementation

[![CI - Build, scan and validate](https://github.com/Vrushali-1971/todo-notes-app/actions/workflows/ci.yaml/badge.svg)](https://github.com/Vrushali-1971/todo-notes-app/actions/workflows/ci.yaml)

## Overview

**todo-notes-app** is a full-stack task and note-management web application built with **Python (Flask)**, served via **Gunicorn**, and backed by **MySQL**.

Intentionally designed with a focused application layer, this project serves as an **end-to-end DevOps implementation**—currently demonstrating containerization with **Docker** and production-grade orchestration on **Kubernetes** and a **GitHub Actions** CI pipeline.

- Tools are added step by step, and every decision is documented in [docs/](docs/)

## Live Application UI (End-to-End Routing & Persistence)
Confirms the web interface served via Envoy Gateway API (`http://<node-ip>:30080`) with todos and notes persisted in MySQL.

![TaskSpace Browser UI](./docs/screenshots/app-ui.jpg)

## Features
Application
- Create, view, update, and delete todos and notes with each entry saved alongside its date and timestamp.

**DevOps**
- Multi-stage Docker image (`python:3.12-slim`) with a non-root user for a smaller, more secure runtime
- Single-command local environment with Docker Compose, health checks, and `.env` secret injection
- Kubernetes manifests for the Flask/Gunicorn web tier and MySQL database
- MySQL on a `StatefulSet` with a Headless `Service` (`clusterIP: None`) and a dedicated `PVC`
- `Secrets` and `ConfigMaps` injected into workloads to decouple configuration from code
- Envoy Gateway API (`GatewayClass`, `Gateway`, `HTTPRoute`) routing HTTP traffic via `todo-route` (`PathPrefix: /`)
- `metrics-server` and `HorizontalPodAutoscaler` (`HPA`) for CPU-based autoscaling
- Automated **GitHub Actions CI pipeline** triggered on `push` and `pull_request` that:
  - Lints Python code with `flake8` and runs static security analysis with `bandit`
  - Validates Kubernetes YAML manifests against official schemas using `kubeconform`
  - Builds the Docker image locally first (`load: true`), scans it for `HIGH`/`CRITICAL` CVEs with **Trivy**, and uploads the scan report as a workflow artifact
  - Authenticates with Docker Hub and pushes only verified images (dual-tagged with `github.sha` and `latest`)
- Infrastructure Provisioning & Deployment (Terraform + EKS)
  - VPC & Networking: Used official Terraform AWS modules to provision a custom VPC (`10.0.0.0/16`) across two Availability Zones, automatically configuring two public 
    subnets, two private subnets, an Internet Gateway, a single NAT Gateway, and route tables.
  - EKS Cluster & IAM: Provisioned an Amazon EKS control plane and a managed node group of two EC2 worker nodes using Terraform modules, attaching least-privilege IAM roles 
    and policies for secure AWS service access without hardcoded credentials.
  - Cluster Connection & App Deployment: Configured local `kubectl` access via `aws eks update-kubeconfig` and deployed the Kubernetes manifests (Deployments, Services, MySQL 
    StatefulSet with PVCs, and HPA) onto the cluster.
  

## Architecture

```mermaid
flowchart LR
    Dev(["Push / PR"]) --> CI

    subgraph CI["GitHub Actions CI"]
        direction TB
        Lint["Flake8 & Bandit"] --> Scan["Build & Trivy Scan"]
        K8sVal["Kubeconform"] --> Scan
    end

    Scan -->|"Verified"| Reg[("Docker Hub")]
    Reg -.->|"Pulls"| Web

    User(["User :30080"]) --> GW

    subgraph K8s["Kubernetes Cluster (Kind)"]
        direction LR
        subgraph Ingress["Envoy Gateway API"]
            direction TB
            GC["GatewayClass: eg"] -.-> GW["Gateway: todo-gateway"]
            GW --> Route["HTTPRoute: todo-route"]
        end

        subgraph App["App Tier"]
            direction TB
            Svc["Service: web-service"] --> Web["Deployment: web<br/>Flask + Gunicorn"]
            HPA["HPA (metrics-server)"] -.-> Web
            Cfg["ConfigMap & Secret"] -.-> Web
        end

        subgraph DB["Data Tier"]
            direction TB
            HSvc["Headless Svc :3306"] --> MySQL["StatefulSet: mysql-0"]
            MySQL <--> PVC[("PVC")]
        end

        Route --> Svc
        Web -->|"initContainer + DNS"| HSvc
    end
```

## Tech Stack

| Layer | Tool | Purpose |
|-------|------|---------|
| Backend | Python, Flask | Web application and API |
| App server | Gunicorn | Production WSGI server |
| Database | MySQL | Persistent data storage |
| Containers | Docker (multi-stage) | Build small, reproducible images |
| Local orchestration | Docker Compose | Run app + database with one command |
| Orchestration | Kubernetes (kind) | Deploy, scale, and manage workloads |
| Database workload | StatefulSet + headless Service | Stable pod identity and storage |
| Traffic | Envoy Gateway API (`Gateway`, `HTTPRoute`) | L7 HTTP path-based ingress routing |
| Autoscaling | metrics-server + HPA | Scale pods on CPU usage |
| CI & Security | GitHub Actions, Flake8, Bandit, Kubeconform, Docker Buildx, Trivy | Automated linting, manifest validation, image building, CVE scanning, and registry publishing |
| Infrastructure as Code | Terraform | Provision modular VPC, EKS cluster, worker nodes, and IAM roles |
| Cloud Platform | AWS (VPC, EKS, EC2, IAM, EBS) | Managed Kubernetes cluster, isolated networking, and persistent block storage |

## Project Structure

```text
todo-notes-app/
├── .github/workflows/
│   └── ci.yaml                         # GitHub Actions CI pipeline
├── app/                                # Flask application source code
├── docs/                               # Architecture guides & verification screenshots
│   ├── 01-docker-architecture.md       # Multi-stage image build & Docker Compose guide
│   ├── 02-kubernetes-architecture.md   # StatefulSet, Gateway API, HPA & cluster setup
│   ├── 03-github-actions.md            # CI pipeline breakdown, security gates & proof
│   ├── 04-terraform-architecture.md    # AWS VPC, EKS cluster & IAM provisioning guide
│   └── screenshots/                    # Execution proof screenshots (Compose, K8s, CI, Terraform)
├── k8s/                                # Kubernetes manifests
├── templates/                          # HTML templates for the Flask frontend
├── terraform/                          # Terraform IaC modules for AWS VPC, EKS & IAM
├── .dockerignore                       # Excludes unnecessary files from Docker build context
├── .gitignore                          # Git ignore rules
├── Dockerfile                          # Multi-stage production container build
├── docker-compose.yaml                 # Local multi-container setup
└── init.sql                            # Initial MySQL database and table schema
```

## Prerequisites

Make sure the following tools are installed before running the project locally or on Kubernetes:

* **Git** — Clone the repository
* **Docker & Docker Compose (v2+)** — Build images and run the local multi-container environment
* **Kind** — Spin up a local multi-node or single-node Kubernetes cluster
* **kubectl** — Apply manifests and interact with the cluster
* **Terraform (v1.5+)** — Provision AWS VPC and EKS infrastructure
* **AWS CLI (v2+)** — Authenticate with AWS and configure `kubeconfig` for EKS

## Getting Started

### 1. Clone the Repository
```bash
git clone https://github.com/Vrushali-1971/todo-notes-app.git
cd todo-notes-app

docker compose up -d --build
```

Open <http://localhost:5000> 

Stop everything:

```bash
docker compose down        # keep data
docker compose down -v     # remove data volume too
```

## Kubernetes Deployment

**1. Create the cluster**

```bash
kind create cluster --name todo
```

**2. Install metrics-server and the Gateway API controller**

```bash
kubectl apply -f k8s/gateway.yaml

kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
```

**3. Apply the manifests**

```bash
kubectl apply -f k8s/
```

**4. Check the rollout**

```bash
kubectl get pods,svc,pvc
kubectl get gateway,httproute
kubectl get hpa
```

**5. Access the app**

```bash
http://<your-public-ip>:30080
```

**Clean up**

```bash
kubectl delete -f k8s/
kind delete cluster --name todo
```

## CI/CD Pipeline (GitHub Actions)

The CI workflow ([`.github/workflows/ci.yaml`](.github/workflows/ci.yaml)) runs automatically on every `push` and `pull_request` to `main`—no manual CLI command is required.

To run this pipeline on a forked repository, configure two repository secrets under **Settings → Secrets and variables → Actions**:
* `DOCKERHUB_USERNAME` — Your Docker Hub username
* `DOCKERHUB_TOKEN` — A Docker Hub Personal Access Token with **Read & Write** permissions

## Configuration

| Variable / Key | Description | Source |
|----------------|-------------|--------|
| `DB_HOST` | Database hostname (`db`) | ConfigMap |
| `DB_PORT` | MySQL database port (`3306`) | ConfigMap |
| `DB_NAME` | Target database name (`todo_notes`) | ConfigMap |
| `DB_USER` | Application database username (`todo_user`) | ConfigMap |
| `init.sql` | Initial database and `notes` table schema mounted into MySQL | ConfigMap |
| `DB_PASSWORD` | Application database user password | Secret |
| `MYSQL_ROOT_PASSWORD` | Root password for the MySQL instance | Secret |
| `FLASK_SECRET_KEY` | Secret key used by Flask for session security | Secret |

> Secrets in this repository use placeholder values for local learning only. For production deployments, inject credentials via an external secrets manager or sealed secrets.

## Terraform (VPC + EKS)

**Deployment Workflow:**
```bash
# 1. Provision VPC and EKS infrastructure
terraform init
terraform apply -auto-approve

# 2. Configure local kubectl context
aws eks update-kubeconfig --region <your-region> --name <cluster-name>

# 3. Deploy Kubernetes manifests
kubectl apply -f k8s/

# Access app on browser
http://EXTERNAL-IP:5000
```

## Verification

### 1. Local Docker Compose Environment
Verifies the multi-container build (`docker compose up --build -d`) and confirms both `web` and `db` services are running in a healthy state.

![Docker Compose Build](./docs/screenshots/docker-compose-build.jpg)
![Docker Compose Healthy Services](./docs/screenshots/docker-compose-ps.jpg)

### 2. Kubernetes Workloads, Persistence & Traffic Routing
Confirms all pods, services, the MySQL `PersistentVolumeClaim`, and the Envoy `Gateway` / `HTTPRoute` resources are active and bound.

![Kubernetes Workloads and PVC](./docs/screenshots/k8s-workloads.jpg)
![Envoy Gateway API Routing](./docs/screenshots/k8s-gateway.jpg)

### 3. Live HPA CPU Autoscaling
Demonstrates `metrics-server` reporting live CPU utilization and `HorizontalPodAutoscaler` scaling web replicas automatically under load.

![Kubernetes HPA Autoscaling](./docs/screenshots/k8s-hpa-load-test.jpg)

### 4. GitHub Actions CI Pipeline
Shows `lint-and-test` and `validate-k8s` passing as quality gates before triggering `Build-push` to scan and publish the verified image.

![GitHub Actions CI Workflow Graph](./docs/screenshots/ci-workflow-graph.jpg)

### 5. Terraform (VPC + EKS)
Shows cluster & CSI Driver Readiness
![EKS nodes and EBS CSI driver pods ready](./docs/screenshots/verification-1.jpg)

Shows Dynamic Storage & LoadBalancer
![StorageClass, PVC, pods, HPA, and LoadBalancer service verification](./docs/screenshots/verification-2.jpg)

EKS cluster and EC2 worker nodes verification on AWS console
![EKS cluster](./docs/screenshots/eks-cluster.jpg)

![Instances](./docs/screenshots/instances.jpg)


## Troubleshooting

| Problem | Cause | Fix |
|---------|-------|-----|
| `500 Internal Server Error` when deleting notes in the browser | Web pod served requests before MySQL was ready or held an unhealthy connection | Configured `readinessProbe` and `livenessProbe` on `/health` so Kubernetes gates traffic until the app is ready and restarts hung pods |
| Web pod stuck in `Init:Error` / `Init:CrashLoopBackOff` (`initContainer` never completing) | Shell syntax error in the `initContainer` `command` block while polling MySQL readiness | Inspected logs with `kubectl logs <pod-name> -c <init-container-name>`, fixed the shell syntax in `command`, and reapplied the `Deployment` |
| Overlapping Gateway API routes for `/` and `/health` | Separate `HTTPRoute` manifests both defined `PathPrefix: /` for `todo-gateway` | Removed the redundant route manifest and routed all traffic cleanly through `todo-route` (`PathPrefix: /`) |
| `lint-and-test` CI job failed on `bandit` security check (`B104`) | Hardcoded `0.0.0.0` interface binding in Flask application code | Externalized host binding to `FLASK_HOST` env variable (defaulting to `127.0.0.1` in code, injected as `0.0.0.0` in K8s) |
| `build-and-push` CI job failed at Trivy scan (`exit-code: 1`) | Unpatched `HIGH`/`CRITICAL` OS vulnerabilities in the base Debian image | Added `apt-get update && apt-get upgrade -y` in the `Dockerfile` to patch OS packages during image build |
| `build-and-push` CI job failed when pushing image to Docker Hub | Docker Hub access token in GitHub Secrets only had `Read-only` repository permissions | Regenerated the Docker Hub token with `Read & Write` permissions and updated `DOCKERHUB_TOKEN` |
| `ebs-csi-controller` pods failed to authenticate with AWS EC2 APIs (`EC2MetadataError` / IMDS timeout), leaving the MySQL PVC in `Pending` state. | Containerized pods add an extra network hop when querying EC2 Instance Metadata Service (IMDSv2), hitting the default hop limit of `1`. | Updated the node group configuration in `terraform/eks.tf` to set `http_put_response_hop_limit = 2` (and attached `AmazonEBSCSIDriverPolicy`), then re-applied Terraform. |

> Full CI troubleshooting details and before/after Trivy scan reports are documented in [`docs/03-github-actions.md`](docs/03-github-actions.md).


## Roadmap

- [x] Dockerize with a multi-stage build
- [x] Docker Compose environment
- [x] Kubernetes manifests
- [x] StatefulSet for MySQL
- [x] Gateway API with canary routing
- [x] HPA with metrics-server
- [x] CI/CD pipeline (GitHub Actions)
- [x] Infrastructure as Code (Terraform)
- [ ] Configuration management (Ansible)
- [ ] Monitoring (Prometheus and Grafana)
- [ ] GitOps (Argo CD)

## Documentation

- [`docs/01-docker-architecture.md`](docs/01-docker-architecture.md) — Multi-stage Docker build optimizations, non-root runtime security, and Docker Compose setup
- [`docs/02-kubernetes-architecture.md`](docs/02-kubernetes-architecture.md) — Cluster architecture, MySQL StatefulSet persistence, Envoy Gateway API routing, and HPA autoscaling
- [`docs/03-github-actions.md`](docs/03-github-actions.md) — GitHub Actions CI pipeline, security gates (`flake8`, `bandit`, `kubeconform`, `Trivy`), troubleshooting, and execution proof
- [`docs/04-terraform-architecture.md`](docs/04-terraform-architecture.md) - Documentation of provisioning VPC and EKS cluster with Terraform, troubleshooting and execution proof 

## Author
**Vrushali**
GitHub: [@Vrushali-1971](https://github.com/Vrushali-1971)
