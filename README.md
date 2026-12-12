# PulseOrder

> **Production-Grade Cloud-Native Order Processing Microservice** — End-to-end automated CI/CD, declarative GitOps reconciliation, hardened Kubernetes runtime security, restart-durable storage, and Prometheus/Grafana observability.

`CI/CD: Jenkins` · `GitOps: Argo CD` · `Orchestration: Kubernetes` · `Observability: Prometheus & Grafana` · `Status: Phase 4 Complete`

---

## Project Overview

**PulseOrder** is an idempotent order-processing and outbox microservice built on Python (`ThreadingHTTPServer`) and delivered end-to-end through modern DevOps practices. Every change pushed to GitHub triggers an automated Jenkins pipeline that builds an immutable `sha-<short-sha>` image, publishes to GitHub Container Registry (GHCR), updates Kubernetes manifests on `main`, and lets Argo CD reconcile the `pulseorder` namespace into a `Synced` and `Healthy` state.

Rather than stopping at a basic container deployment, PulseOrder enforces non-root container execution, a read-only root filesystem, disabled service account token mounts, `NetworkPolicy` isolation, atomic state persistence on a `1Gi` `ReadWriteOnce` `PersistentVolumeClaim` (`/data/pulseorder-state.json`), and metric scraping via a Kubernetes `ServiceMonitor` into Prometheus and Grafana.

---

## Technology Stack

| Layer | Technologies & Tools |
| :--- | :--- |
| **Application & Runtime** | Python 3.12 (`ThreadingHTTPServer`), Docker (`python:3.12-slim`), REST API (`/health`, `/orders`, `/outbox/dispatch-sim`, `/metrics`) |
| **CI/CD & Registry** | Jenkins (`Jenkinsfile`), GitHub, GitHub Container Registry (`ghcr.io/mustururafi/pulseorder`) |
| **GitOps & Orchestration** | Argo CD, Kubernetes (`Deployment`, `Service`, `PersistentVolumeClaim`, `NetworkPolicy`, liveness/readiness probes) |
| **Security & Hardening** | Non-root user (`UID 10001`), `readOnlyRootFilesystem: true`, `automountServiceAccountToken: false`, `NetworkPolicy` isolation |
| **Storage & Observability** | `1Gi` `ReadWriteOnce` `PersistentVolumeClaim` (`pulseorder-data-pvc`), `kube-prometheus-stack`, `ServiceMonitor`, Prometheus, Grafana |
| **Infrastructure Baseline** | Ansible (`ansible/site.yml`, `pulseorder_host` role), PostgreSQL reference schema (`db/init.sql`) |

---

## Architecture

PulseOrder connects source control, container build automation, declarative GitOps convergence, hardened Kubernetes execution, durable storage, and metrics scraping across a clean end-to-end delivery and runtime pipeline:

```mermaid
flowchart LR
    Dev["Developer"] --> GitHub["GitHub\n(main)"]
    GitHub --> Jenkins["Jenkins\n(Build sha- tag)"]
    Jenkins --> GHCR["GHCR\n(Container Registry)"]
    Jenkins -->|"Update manifest on main"| GitHub
    GitHub --> ArgoCD["ArgoCD\n(pulseorder App)"]
    ArgoCD --> K8s["Kubernetes\n(pulseorder ns)"]
    K8s --> API["PulseOrder API\n(:8080 + /data PVC)"]
    API --> Prom["Prometheus\n(ServiceMonitor scrape)"]
    Prom --> Grafana["Grafana\n(Dashboards & Explore)"]
```

---

## Features

* **CI/CD with Jenkins:** Builds immutable `ghcr.io/mustururafi/pulseorder:sha-<short-sha>` container images on code changes, pushes artifacts to GHCR, and updates `k8s/base/deployment-service-netpol.yaml` on `main`.
* **GitOps with ArgoCD:** Tracks `k8s/base/` in Git and continuously reconciles the `pulseorder` application to `Synced` and `Healthy` status without manual `kubectl apply` drift.
* **Kubernetes Deployment:** Runs `pulseorder-api` with `ClusterIP` service routing (`TCP 8080`) and `/health` liveness and readiness probes for reliable rollouts and traffic readiness.
* **Security Hardening:** Enforces non-root execution (`UID 10001`), `readOnlyRootFilesystem: true`, `automountServiceAccountToken: false`, and `NetworkPolicy/pulseorder-api-default-isolation` traffic restrictions.
* **Persistent Storage:** Mounts `pulseorder-data-pvc` (`1Gi`, `ReadWriteOnce`) at `/data` and atomically writes `/data/pulseorder-state.json` via temporary file replacement (`os.replace`) so orders, idempotency keys, outbox events, and counters survive pod restarts.
* **Prometheus Monitoring:** Exposes application counters at `/metrics` and integrates with `kube-prometheus-stack` via `ServiceMonitor/pulseorder-api` and `Service/pulseorder-api` (`app: pulseorder-api`).
* **Grafana Observability:** Connects to Prometheus so scraped order and outbox series can be explored and visualized across dashboards.
* **Rollback Testing:** Validates deterministic rollbacks through Git history and Argo CD revision reconciliation alongside pod-restart recovery checks.

---

## Repository Layout

```text
pulseorder/
├── .env.phase2              # Local Phase 2 environment baseline (gitignored)
├── .gitignore
├── Dockerfile
├── Jenkinsfile
├── README.md
├── ansible/                 # Phase 2 host baseline playbook, inventory, and role
├── app/
│   └── server.py            # Order API, idempotency, outbox simulation, state & /metrics
├── db/
│   └── init.sql             # Reference relational schema (orders, idempotency, outbox)
├── docs/
│   └── PORTFOLIO.md         # Phase 5 portfolio documentation, architecture & interview guide
├── k8s/
│   └── base/
│       ├── deployment-service-netpol.yaml
│       └── namespace-and-rbac.yaml
└── scripts/
    └── floci_scope_check.sh
```

## Quick Verification Commands

```powershell
kubectl.exe get application pulseorder -n argocd -o wide
kubectl.exe get pvc,svc,servicemonitor,netpol,pods -n pulseorder -o wide
kubectl.exe exec -n pulseorder deploy/pulseorder-api -- python3 -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/health').read().decode())"
```