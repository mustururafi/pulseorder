# PulseOrder — Cloud-Native Order Processing & Outbox Service

PulseOrder is an order-processing microservice built on Python (`ThreadingHTTPServer`) and operationalized end-to-end with **Jenkins**, **GitHub Container Registry (GHCR)**, **Argo CD**, **Kubernetes**, **NetworkPolicy**, a **1Gi ReadWriteOnce PersistentVolumeClaim**, and **Prometheus / Grafana** via `kube-prometheus-stack`.

## Key Capabilities & Operational Guarantees

* **Idempotent Order Creation & Outbox Dispatch:** Supports `Idempotency-Key` request hashing (`201` on new orders, `200` with `idempotent_replay: true` on identical replays, and `409` on payload mismatch) alongside transactional outbox event recording and dispatch simulation (`/outbox/dispatch-sim`).
* **Automated CI & GitOps Delivery:** Jenkins builds `ghcr.io/mustururafi/pulseorder:sha-<short-sha>`, pushes to GHCR, updates `k8s/base/deployment-service-netpol.yaml` on `main`, and Argo CD reconciles the `pulseorder` application (`Synced` and `Healthy`).
* **Hardened Runtime & Network Isolation:** Runs as non-root (`UID 10001`) with `readOnlyRootFilesystem: true`, `automountServiceAccountToken: false`, `/health` liveness/readiness probes, and `NetworkPolicy/pulseorder-api-default-isolation`.
* **Durable State Across Pod Restarts:** Atomically persists orders, idempotency records, outbox events, processed event IDs, and counters to `/data/pulseorder-state.json` on `pulseorder-data-pvc` (`1Gi`, `ReadWriteOnce`).
* **Prometheus & Grafana Observability:** Exposes `/metrics` on TCP `8080`, scraped via `Service/pulseorder-api` (`app: pulseorder-api`) and `ServiceMonitor/pulseorder-api` (`release: monitoring`), with Grafana available for visualization.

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
