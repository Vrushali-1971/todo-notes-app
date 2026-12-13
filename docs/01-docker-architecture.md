# Containerization (Docker and Docker Compose)

---

## What I added:

### Dockerfile & Image Optimization
* **Base Image (`python:3.12-slim`):** Chosen over the full Python image to strip out unnecessary OS packages and utilities, reducing both image footprint and attack surface.

- **Multi-Stage Build & Image Size Evolution:** Separated the build stage (installing dependencies and compiling wheels) from the final runtime stage so build tools and `pip` caches are excluded from the production image—initially reducing the image size from **~201 MB** (single-stage) to **~193 MB**. Later, while integrating GitHub Actions CI, `apt-get upgrade` was added to the runtime stage to patch OS-level CVEs flagged by Trivy, trading ~29 MB of extra layer size for improved security and bringing the final image to **~222 MB** uncompressed on disk (**~75 MB** compressed on Docker Hub).

* **Non-Root Execution:** Created a dedicated non-root user and transferred application directory ownership (`chown`) so the container runs with least-privilege permissions, mitigating privilege escalation risks while keeping file read/write access intact.

- Check Dockerfile - [Dockerfile](./Dockerfile)

- Built the Docker image using the Dockerfile

Commands used: 
```bash
docker build -t todo-notes-app:v2 .    # Builds and tags the image using Dockerfile in the current folder
docker images                          # Shows docker images
```

* **Verification:**

![Docker-build](./docs/screenshots/build-docker-image.jpg)

![Single-stage-build](./docs/screenshots/single-stage-build.jpg)

![Docker-images](./docs/screenshots/docker-images.jpg)

---

### Local Multi-Container Orchestration (Docker Compose)

* **Why Docker Compose:** Orchestrated the multi-container **Flask/Gunicorn** and **MySQL** stack locally using a single declarative configuration (`docker-compose.yaml`) and one command (`docker compose up -d`), replacing error-prone manual `docker run` CLI flags.

* **Networking & Persistence:** Automatically provisioned a custom bridge network for isolated service-to-service DNS resolution between the app and database, while mounting a persistent volume to preserve MySQL data across container restarts.

* **Configuration & Secrets Management (`.env`):** Externalized database credentials (`DB_PASSWORD`, `MYSQL_ROOT_PASSWORD`, and `FLASK_SECRET_KEY`) into an untracked `.env` file interpolated into `web` and `db` services at runtime, keeping sensitive secrets out of source code and version control while defining non-sensitive service defaults (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`) directly in `docker-compose.yaml`.

* **Startup Ordering & Health Checks (`healthcheck` + `depends_on`):** Configured container health checks to verify MySQL readiness and Flask/Gunicorn responsiveness, pairing `depends_on` (`condition: service_healthy`) on the `web` service so the application waits until `db` is ready to accept connections—preventing startup race conditions and connection errors.

* **Service Discovery & App-to-DB Connectivity:** The Flask/Gunicorn `web` service connects to MySQL on port `3306` using the service hostname `db` (injected via `.env`). Because both containers run on a custom user-defined bridge network, Docker's embedded DNS dynamically resolves `db` to the database container's IP address—eliminating fragile hardcoded IPs that break across container restarts.

- Check Compose file - [docker-compose.yaml](./docker-compose.yaml)

* **Commands run:**
```bash
docker compose up --build -d
docker compose ps
```

* **Verification:**

![Build](./docs/screenshots/docker-compose-build.jpg)

![Containers](./docs/screenshots/docker-compose-ps.jpg)

---
