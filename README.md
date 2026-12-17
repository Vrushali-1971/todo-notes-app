# todo-notes-app — End-to-End DevOps Implementation

[![CI - Build, scan and validate](https://github.com/Vrushali-1971/todo-notes-app/actions/workflows/ci.yaml/badge.svg)](https://github.com/Vrushali-1971/todo-notes-app/actions/workflows/ci.yaml)

## Overview

**todo-notes-app** is a full-stack task and note-management web application built with **Python (Flask)**, served via **Gunicorn**, and backed by **MySQL**.

Intentionally designed with a focused application layer, this project serves as an **end-to-end DevOps implementation**—currently demonstrating containerization with **Docker** and production-grade orchestration on **Kubernetes** and **GitHub Actions** ci pipeline.

- Tools are added step by step, and every decision is documented in [docs/](docs/)

### 5. Live Application UI (End-to-End Routing & Persistence)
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

## Architecture
```mermaid
flowchart TB
    Dev(["Developer Push / PR"]) --> CI

    subgraph CI["GitHub Actions CI Pipeline"]
        Lint["1. Lint & Security<br/>(Flake8 + Bandit)"]
        K8sVal["2. Manifest Validation<br/>(Kubeconform)"]
        BuildScan["3. Build & Trivy CVE Scan<br/>(Exit on HIGH/CRITICAL)"]
        Lint & K8sVal --> BuildScan
    end

    BuildScan -->|"Verified Image"| Registry[("Docker Hub<br/>vrushalicloud/todo-notes-app")]
    Registry -.->|"Pulls Image"| WebDeploy

    User(["External User / Client"]) -->|"HTTP :30080 (NodePort)"| GW

    subgraph K8s["Kubernetes Cluster (Kind)"]
        subgraph GatewayLayer["L7 Ingress — Envoy Gateway API"]
            GC["GatewayClass: eg<br/>(EnvoyProxy: kind-proxy-config)"] -.->|"Configures"| GW
            GW["Gateway: todo-gateway<br/>Listener: HTTP :80"] -->|"parentRefs"| Route1["HTTPRoute: todo-route<br/>PathPrefix: /"]
        end

        subgraph AppLayer["Stateless Application Tier"]
            WebSvc["Service: web-service<br/>Type: ClusterIP (:5000)"]
            HPA["HorizontalPodAutoscaler (HPA)<br/>Scales on CPU via metrics-server"] -.->|"Scales Replicas"| WebDeploy
            WebDeploy["Deployment: web<br/>Flask + Gunicorn (:5000)<br/>Non-root | Liveness & Readiness Probes"]
            CM["ConfigMap<br/>(DB_HOST, DB_PORT, DB_NAME)"] -.->|"Injects Env"| WebDeploy
            Sec["Secret<br/>(DB_USER, DB_PASSWORD)"] -.->|"Injects Env"| WebDeploy
        end

        subgraph DataLayer["Stateful Database Tier"]
            HeadlessSvc["Headless Service: mysql-headless<br/>clusterIP: None (:3306)"]
            MySQL["StatefulSet: mysql-0<br/>MySQL (:3306)"]
            PVC[("PersistentVolumeClaim (PVC)<br/>/var/lib/mysql")]
            Sec -.->|"Injects Credentials"| MySQL
        end

        Route1 -->|"backendRefs :5000"| WebSvc
        WebSvc --> WebDeploy
        WebDeploy -->|"1. initContainer waits for DB<br/>2. DNS: mysql-0.mysql-headless:3306"| HeadlessSvc
        HeadlessSvc --> MySQL
        MySQL <-->|"Persistent Storage"| PVC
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
│   └── screenshots/                    # Execution proof screenshots (Compose, K8s, CI)
├── k8s/                                # Kubernetes manifests
├── templates/                          # HTML templates for the Flask frontend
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

## Troubleshooting

| Problem | Cause | Fix |
|---------|-------|-----|
| `500 Internal Server Error` when deleting notes in the browser | Web pod served requests before MySQL was ready or held an unhealthy connection | Configured `readinessProbe` and `livenessProbe` on `/health` so Kubernetes gates traffic until the app is ready and restarts hung pods |
| Web pod stuck in `Init:Error` / `Init:CrashLoopBackOff` (`initContainer` never completing) | Shell syntax error in the `initContainer` `command` block while polling MySQL readiness | Inspected logs with `kubectl logs <pod-name> -c <init-container-name>`, fixed the shell syntax in `command`, and reapplied the `Deployment` |
| `HPA` displays `<unknown>` for CPU metrics | `metrics-server` missing or CPU `requests` not defined in `Deployment` | Installed `metrics-server` and defined `resources.requests.cpu` on the `web` container |
| Overlapping Gateway API routes for `/` and `/health` | Separate `HTTPRoute` manifests both defined `PathPrefix: /` for `todo-gateway` | Removed the redundant route manifest and routed all traffic cleanly through `todo-route` (`PathPrefix: /`) |
| `lint-and-test` CI job failed on `bandit` security check (`B104`) | Hardcoded `0.0.0.0` interface binding in Flask application code | Externalized host binding to `FLASK_HOST` env variable (defaulting to `127.0.0.1` in code, injected as `0.0.0.0` in K8s) |
| `build-and-push` CI job failed at Trivy scan (`exit-code: 1`) | Unpatched `HIGH`/`CRITICAL` OS vulnerabilities in the base Debian image | Added `apt-get update && apt-get upgrade -y` in the `Dockerfile` to patch OS packages during image build |
| `build-and-push` CI job failed when pushing image to Docker Hub | Docker Hub access token in GitHub Secrets only had `Read-only` repository permissions | Regenerated the Docker Hub token with `Read & Write` permissions and updated `DOCKERHUB_TOKEN` |

> Full CI troubleshooting details and before/after Trivy scan reports are documented in [`docs/github-actions.md`](docs/github-actions.md).


## Roadmap

- [x] Dockerize with a multi-stage build
- [x] Docker Compose environment
- [x] Kubernetes manifests
- [x] StatefulSet for MySQL
- [x] Gateway API with canary routing
- [x] HPA with metrics-server
- [x] CI/CD pipeline (GitHub Actions)
- [ ] Infrastructure as Code (Terraform)
- [ ] Configuration management (Ansible)
- [ ] Monitoring (Prometheus and Grafana)
- [ ] GitOps (Argo CD)

## Documentation

- [`docs/docker.md`](docs/01-docker-architecture.md) — Multi-stage Docker build optimizations, non-root runtime security, and Docker Compose setup
- [`docs/kubernetes.md`](docs/02-kubernetes-architecture.md) — Cluster architecture, MySQL StatefulSet persistence, Envoy Gateway API routing, and HPA autoscaling
- [`docs/github-actions.md`](docs/github-actions.md) — GitHub Actions CI pipeline, security gates (`flake8`, `bandit`, `kubeconform`, `Trivy`), troubleshooting, and execution proof


## Author
**Vrushali**
GitHub: [@Vrushali-1971](https://github.com/Vrushali-1971)
