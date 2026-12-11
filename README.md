# todo-notes-app — End-to-End DevOps Implementation

## Overview

**todo-notes-app** is a full-stack task and note-management web application built with **Python (Flask)**, served via **Gunicorn**, and backed by **MySQL**. Users can create, edit, and delete daily to-dos and notes, with each entry saved alongside its date and timestamp.

Intentionally designed with a focused application layer, this project serves as an **end-to-end DevOps implementation**—currently demonstrating containerization with **Docker** and production-grade orchestration on **Kubernetes**.

## Tech Stack
* **Application & Database:** Python (Flask), Gunicorn, MySQL
* **Containerization:** Docker
* **Orchestration & Networking:** Kubernetes (`StatefulSet`, `HPA`, `initContainers`, Probes), Envoy Gateway API (`GatewayClass`, `Gateway`, `HTTPRoute`), `ClusterIP` & Headless Services
* **Infrastructure:** AWS EC2

## Roadmap (In Progress)
* [ ] **CI/CD Automation:** GitHub Actions pipeline for automated image builds, security scans, and deployment
* [ ] **Infrastructure as Code & Configuration:** Terraform (AWS provisioning) and Ansible (server configuration)
* [ ] **Observability:** Prometheus, Grafana, and Loki for metrics and centralized logging

## Containerization (Docker & Docker Compose)

### Dockerfile & Image Optimization
* **Base Image (`python:3.12-slim`):** Chosen over the full Python image to strip out unnecessary OS packages and utilities, reducing both image footprint and attack surface.

* **Multi-Stage Build:** Separated the build stage (installing dependencies and compiling wheels) from the final runtime stage so build tools and `pip` caches are excluded from the production image—reducing the final image size from **~201 MB to ~150 MB**.

* **Non-Root Execution:** Created a dedicated non-root user and transferred application directory ownership (`chown`) so the container runs with least-privilege permissions, mitigating privilege escalation risks while keeping file read/write access intact.

### Local Multi-Container Orchestration (Docker Compose)

* **Why Docker Compose:** Orchestrated the multi-container **Flask/Gunicorn** and **MySQL** stack locally using a single declarative configuration (`docker-compose.yaml`) and one command (`docker compose up -d`), replacing error-prone manual `docker run` CLI flags.

* **Networking & Persistence:** Automatically provisioned a custom bridge network for isolated service-to-service DNS resolution between the app and database, while mounting a persistent volume to preserve MySQL data across container restarts.

* **Configuration & Secrets Management (`.env`):** Externalized database credentials and connection parameters into an untracked `.env` file injected into both `web` and `db` services, keeping sensitive secrets out of source code and version control.

* **Startup Ordering & Health Checks (`healthcheck` + `depends_on`):** Configured container health checks to verify MySQL readiness and Flask/Gunicorn responsiveness, pairing `depends_on` (`condition: service_healthy`) on the `web` service so the application waits until `db` is ready to accept connections—preventing startup race conditions and connection errors.

* **Service Discovery & App-to-DB Connectivity:** The Flask/Gunicorn `web` service connects to MySQL on port `3306` using the service hostname `db` (injected via `.env`). Because both containers run on a custom user-defined bridge network, Docker's embedded DNS dynamically resolves `db` to the database container's IP address—eliminating fragile hardcoded IPs that break across container restarts.

![Docker Compose Architecture](docs/screenshots/docker-compose-architecture.png)

