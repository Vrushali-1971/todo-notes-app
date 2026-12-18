# GitHub Actions CI Pipeline

## Overview
Automated Continuous Integration (CI) pipeline that lints Python code, scans for security vulnerabilities, validates Kubernetes manifests, builds the Docker image locally, scans the image with Trivy, and pushes only verified images to Docker Hub.

- **Workflow file:** [`ci.yaml`](../.github/workflows/ci.yaml)

---

## Workflow Breakdown & Architecture Decisions

### 1. Workflow Triggers (`push` and `pull_request`)
- Configured the workflow to trigger automatically on `push` and `pull_request` events so every code change is tested and verified before merging into the main branch.

### 2. Job: `lint-and-test`
- **Environment Setup:** Configures Python and installs project dependencies along with `flake8` and `bandit`.

- **Code Linting (`flake8`):** Lints application code to catch common syntax bugs, enforce consistent styling, and flag overly complex logic before runtime.

- **Static Security Analysis (`bandit`):** Scans Python code to catch common security flaws (such as hardcoded secrets or insecure functions) early in the pipeline.

### 3. Job: `validate-k8s`
- **Manifest Validation (`Kubeconform`):** Validates all Kubernetes YAML manifests inside the `k8s/` directory against official Kubernetes schemas to catch syntax errors, typos, and invalid API versions before deployment.

- **Validation Flags (`args: -summary -ignore-missing-schemas k8s/`):**
  - `-summary` prints a clean pass/fail summary count at the end of the job logs for quick debugging.
  - `-ignore-missing-schemas` prevents false-positive failures on Custom Resource Definitions (CRDs)—such as Gateway API resources (`Gateway`, `HTTPRoute`)—that do not ship in the default core Kubernetes schema bundle.
  - `k8s/` targets the exact directory containing all cluster manifests.

### 4. Job: `build-and-push`
- **Job Dependencies (`needs: [lint-and-test, validate-k8s]`):** Acts as a quality gate so the image build does not run if code linting, security checks, or Kubernetes manifest validation fails.

- **Principle of Least Privilege (`permissions: contents: read`):** Restricts the default `GITHUB_TOKEN` to read-only repository access so the job can check out code without risking unauthorized writes to the repository.

- **Checkout Code (`actions/checkout`):** Pulls the repository source code and `Dockerfile` onto the clean GitHub runner so Docker has the build context it needs.

- **Set Up Docker Buildx:** Enables Docker's Buildx engine for modern build features, multi-platform support, and efficient layer caching.

- **Local Docker Build (`load: true`, `push: false`):** Builds the image and loads it directly into the local Docker daemon on the runner (`load: true`) instead of pushing immediately (`push: false`). This allows Trivy to inspect the image locally before it reaches Docker Hub.

- **Dual Image Tagging (`${{ github.sha }}` and `latest`):**
  - **`github.sha`:** Provides an immutable, traceable tag tied directly to the exact Git commit, ensuring reproducible deployments and reliable rollbacks.
  - **`latest`:** Acts as a convenient pointer to the most recent verified build for quick local testing or development pulls.

- **Container Vulnerability Scan (`Trivy` on `${{ github.sha }}`):** Scans only the `github.sha`-tagged image because both tags point to the exact same underlying image digest—scanning `latest` would duplicate work and waste CI minutes. Configured with `severity: 'CRITICAL,HIGH'` and `exit-code: '1'` to fail the pipeline immediately if severe vulnerabilities are detected.

- **Upload Trivy Scan Report (`actions/upload-artifact` / SARIF):** Uploads the Trivy scan results so vulnerability details remain auditable even if a build fails.

- **Log in to Docker Hub (`docker/login-action`):** Authenticates securely with Docker Hub using GitHub Actions Secrets (`DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`) only after the image passes the Trivy scan.

- **Push Verified Image:** Pushes both the `github.sha` and `latest` tags of the verified image to Docker Hub once security checks pass.

---

## Troubleshooting & Challenges Solved

### 1. Bandit Security Flag on All-Interface Binding (`0.0.0.0`)
- **Issue:** During the `lint-and-test` job, `bandit` flagged the application code for binding to all network interfaces (`0.0.0.0`), causing the security check to fail.

- **Root Cause:** Hardcoding `0.0.0.0` triggers Bandit rule `B104` (hardcoded bind all interfaces), as exposing an app on every interface can be a security risk if misconfigured.

- **Fix:** Refactored the application configuration to read the host binding from an environment variable (defaulting safely to `127.0.0.1` for local/CI runs while allowing `0.0.0.0` to be injected via Kubernetes manifests at runtime).

### 2. High-Severity OS Vulnerabilities Failing Trivy Scan (`exit-code: 1`)
- **Issue:** The `build-and-push` job failed at the Trivy scan step with `exit-code: 1` due to unpatched `HIGH` and `CRITICAL` vulnerabilities in the underlying Debian base image packages.

- **Root Cause:** The upstream base image contained outdated OS-level packages with known CVEs.

- **Fix:** Added an `apt-get update && apt-get upgrade -y` layer (along with cache cleanup) in the `Dockerfile` to patch OS packages during the image build, bringing `HIGH` and `CRITICAL` vulnerabilities down to zero so the image passed Trivy verification.

### 3. Docker Hub Authentication Failure During Image Push
- **Issue:** The `build-and-push` job failed when attempting to push the verified image to Docker Hub.

- **Root Cause:** The Docker Hub Personal Access Token (PAT) stored in GitHub Secrets was configured with **Read-only** permissions, which allowed login/pulling but blocked pushing new image tags.

- **Fix:** Regenerated the Docker Hub access token with **Read & Write** repository permissions and updated the `DOCKERHUB_TOKEN` secret in GitHub Actions, enabling successful image pushes.

### 4. Trivy Scan Failed on Newly Patched Debian CVE (`CVE-2026-150246`) Due to Build Cache
* **Symptom:** After a subsequent push, the Trivy step failed (`exit-code: 1`) reporting a `HIGH` severity vulnerability (`CVE-2026-150246` in `login.defs` and `passwd` / `shadow-utils`) with status `fixed` (`1:4.17.5-0+deb13u1`), even though `apt-get upgrade -y` was already present in the `Dockerfile`.
* **Cause:** GitHub Actions Docker Buildx reused the cached `RUN apt-get update && apt-get upgrade -y` layer from an earlier build and did not pull the latest `python:3.12-slim` base image digest, leaving older OS packages in the image. Additionally, documentation-only commits were triggering unnecessary image builds.
* **Fix:**
  1. Added `pull: true` and `no-cache: true` to `docker/build-push-action@v6` in `.github/workflows/ci.yaml` (and removed `cache-from`/`cache-to`) so every CI build fetches the latest base image and executes a fresh `apt-get upgrade`.
  2. Added `paths-ignore` (`'**.md'` and `'docs/**'`) under `on.push` and `on.pull_request` so documentation edits do not trigger redundant CI image builds.

---

## Pipeline Execution Proof

### 1. CI Workflow Dependency Graph
Shows `lint-and-test` (14s) and `validate-k8s` (6s) running in parallel as quality gates before triggering `Build-push` (40s), along with 4 uploaded scan/report artifacts.
![GitHub Actions Workflow Graph](./screenshots/ci-workflow-graph.jpg)

### 2. Static Analysis & Security Linting (`flake8` & `bandit`)
Confirms clean code style validation and zero security findings across 129 lines of Python application code (`bandit -r app/ -ll`).
![Flake8 and Bandit Scan Output](./screenshots/lint-and-bandit-logs.jpg)

### 3. Container Vulnerability Scan — Before vs. After OS Patching
* **Before (`exit-code: 1`):** Trivy detected 56 OS-level vulnerabilities in the unpatched Debian 13.8 base image and blocked the push to Docker Hub.
  ![Trivy Scan Before Fix](./screenshots/trivy-scan-before.jpg)

* **After (`0` Vulnerabilities):** After adding the OS package upgrade layer in the `Dockerfile`, Trivy verified 0 vulnerabilities across both the Debian base image and all Python packages.
  ![Trivy Scan After Fix](./screenshots/trivy-scan-after.jpg)

### 4. Verified Dual-Tagged Images on Docker Hub
Confirms that both the immutable commit SHA tag (`92873727e6e154f8889cf07d3c3b995d56f1d219`) and `latest` point to the exact same verified digest (`85ba43891903`, compressed size `75.23 MB`).
![Docker Hub Repository Tags](./screenshots/dockerhub-tags.jpg)

---
