# Kubernetes Architecture (`todo-notes-app`)

## 1. Pods, Deployment & Service (Web Tier)
* **Pod:** The smallest deployable unit in Kubernetes, wrapping one or more containers. Pods are ephemeral—if a pod dies or restarts, its IP address dies with it.
* **Deployment (`web-deployment`):** Manages stateless application pods, maintains the desired replica count (`2` replicas), and performs zero-downtime rolling updates by waiting for new pods to become `Ready` before terminating old ones.
* **Service (`web-service` & `db`):** Provides a stable network endpoint in front of dynamic pod IPs:
  * **NodePort (`web-service`):** Exposes port `30080` on the EC2 node and forwards external browser traffic to port `5000` on the web pods.
  * **ClusterIP:** Exposes a service on an internal cluster IP so only pods inside the cluster can reach it.
* **How They Connect:**
  * `web-deployment` defines pod labels (`app: web`) inside `spec.template.metadata.labels`.
  * `web-service` uses a matching `selector` (`app: web`) to find those pods and forward incoming traffic from node port `30080` to container port `5000`.

---

## 2. ConfigMap & Secret (Configuration & Credentials)
* **ConfigMap (`todo-config`):** Stores non-sensitive configuration data—specifically `init.sql`, used to create the database schema automatically on first boot.
* **Secret:** Stores sensitive credentials (`MYSQL_ROOT_PASSWORD`, `DB_PASSWORD`) directly in the cluster (excluded from GitHub) to keep passwords out of version control.
* **How They Connect:**
  * **ConfigMap → MySQL Pod:** Defined under `spec.volumes` (`configMap.name: todo-config`) in `mysql-statefulset.yaml` and mounted into `/docker-entrypoint-initdb.d/init.sql` via `volumeMounts` with `subPath: init.sql`.
  * **Secret → Web & MySQL Pods:** Referenced inside container `env` blocks using `valueFrom.secretKeyRef` (or `envFrom`), injecting credentials as environment variables at container startup.

---

## 3. Resource Management & Health Probes
* **Resource `requests` & `limits`:**
  * **`requests`:** Tells the Kubernetes scheduler the minimum CPU and memory to reserve on a node before scheduling the pod.
  * **`limits`:** Caps the maximum CPU and memory a container can consume so a runaway process cannot starve other workloads or crash the node.
* **Readiness Probe:** Checks whether the application inside the pod is ready to accept traffic.
* **Liveness Probe:** Continuously checks if the running container is still responsive.
* **How They Connect:**
  * **Resources → Scheduler & Kubelet:** The scheduler checks `requests` to pick a node with enough capacity; the kubelet enforces `limits` at runtime (terminating containers with `OOMKilled` if memory exceeds limits).
  * **Readiness Probe → Service Endpoints:** Controls the pod's `Ready` condition. When it fails, the `Service` removes the pod's IP from its active endpoints so traffic is not routed to it; once it passes, the IP is added back.
  * **Liveness Probe → Kubelet:** Reports directly to the kubelet on the node—if the probe fails repeatedly, the kubelet kills and restarts the container without changing the pod's `Ready` logic.

---

## 4. StatefulSet & Headless Service (Database Tier)
* **Why Replace Deployment for MySQL:** A standard Deployment treats pods as interchangeable and shares a single volume across replicas, which causes data corruption if multiple database pods write simultaneously.
* **StatefulSet (`mysql-statefulset`):** Manages stateful pods by assigning each pod a predictable, sticky identity (`mysql-statefulset-0`) and enforcing strict ordered creation and reverse-order termination.
* **`volumeClaimTemplates`:** Automatically provisions a dedicated PersistentVolumeClaim (`mysql-storage-mysql-statefulset-0`) for each stateful pod so database records survive pod deletions and restarts.
* **Headless Service (`db`, `clusterIP: None`):** Disables virtual IP load balancing and registers direct DNS records for stateful pods.
* **How They Connect:**
  * **StatefulSet → PVC → PV → Pod:** `volumeClaimTemplates` dynamically generates a PVC named `<template-name>-<pod-name>` (`mysql-storage-mysql-statefulset-0`), binds it to a dynamically provisioned PersistentVolume (PV) on disk, and mounts it to `/var/lib/mysql` inside `mysql-statefulset-0`.
  * **Web Pods → Headless Service → MySQL Pod:** `web-deployment` sets `DB_HOST=db`. Because `db` has `clusterIP: None` and `selector: app=mysql`, CoreDNS resolves `db` directly to `mysql-statefulset-0`'s pod IP (and full DNS `mysql-statefulset-0.db.default.svc.cluster.local`) on port `3306`.
