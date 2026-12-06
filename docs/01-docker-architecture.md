# Containerizing `todo-notes-app` with Docker & Docker Compose

## 1. Project Overview
`todo-notes-app` is a two-tier web application consisting of a **Python/Flask** application tier and a **MySQL 8.0** database tier, allowing users to create, edit, and delete notes and tasks. I containerized the application using a multi-stage **Dockerfile** and orchestrated both tiers locally using **Docker Compose** so the entire stack runs reproducibly with a single command (`docker compose up -d`).

---

## 2. `Dockerfile` Architecture & Design Decisions
* **Base Image (`python:3.9-slim`):** Chosen over the full Python image because it strips unnecessary OS utilities and compilers, reducing image size, pull times, and security vulnerabilities while keeping required Python libraries.

* **Working Directory (`WORKDIR /app`):** Isolates application files from the container's root (`/`) filesystem and prevents path conflicts during builds and runtime.

* **Layer Caching (`COPY requirements.txt .` before `COPY . .`):** Docker caches image layers sequentially. Installing Python dependencies before copying application code ensures that modifying `app.py` reuses the cached dependency layer rather than reinstalling packages from scratch.

* **Multi-Stage Build:** Separates build-time dependencies/caches from the final runtime image, copying only compiled artifacts and installed packages to keep the production image lightweight and secure.

* **Non-Root User (`USER` + `chown`):** Runs the Flask process as a dedicated non-root user instead of `root`, following the principle of least privilege to limit container breakout risks.

---

## 3. `docker-compose.yaml` Architecture & Design Decisions

* **Single-Command Orchestration:** Defines image builds, containers, networks, volumes, health checks, and environment configuration declaratively in one YAML file.

* **Services (`web` & `db`):** `web` builds from the local `Dockerfile`, while `db` pulls the official `mysql:8.0` image.

* **Healthchecks & Startup Order (`healthcheck` + `depends_on`):**
  * Healthchecks verify that MySQL is actually ready to accept queries (not just that the container process started).
  * Pairing `depends_on` with `condition: service_healthy` prevents `web` from starting early and crashing with database connection errors.

* **Persistent Storage (`volumes`):** Mounts a named volume (`mysql-data:/var/lib/mysql`) to the database container so todo records persist even if the container is stopped, recreated, or deleted.

* **Environment Variables (`.env`):** Externalizes configuration (`DB_HOST`, `DB_USER`, `MYSQL_PASSWORD`) from source code so the same Docker image works across environments without rebuilding, while keeping sensitive credentials out of Git.

* **Networking & Internal DNS:** Docker Compose attaches both services to an isolated bridge network with an embedded DNS server (`127.0.0.11`). This allows `web` to reach MySQL using its service name (`db`) instead of fragile, dynamic container IP addresses.
