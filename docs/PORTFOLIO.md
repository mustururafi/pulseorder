# PulseOrder — Phase 5 Portfolio & Interview Guide

## Executive Project Summary

PulseOrder is an end-to-end cloud-native DevOps engineering project built around a containerized Python order-processing microservice (`ThreadingHTTPServer`) operationalized with **Jenkins**, **GitHub Container Registry (GHCR)**, **Argo CD**, **Kubernetes**, **NetworkPolicy**, a **1Gi ReadWriteOnce PersistentVolumeClaim**, and **Prometheus / Grafana** via `kube-prometheus-stack`.

## Architecture Overview

* **Application Tier (`app/server.py`):** Multi-threaded HTTP server on port `8080` serving `/health`, `/orders`, `/outbox/dispatch-sim`, and `/metrics`.
* **Storage Tier (`pulseorder-data-pvc`):** `1Gi` `ReadWriteOnce` volume mounted at `/data`, atomically writing state via temporary file + `os.replace()` to `/data/pulseorder-state.json`.
* **Networking & Isolation:** `Service/pulseorder-api` (`ClusterIP` on TCP `8080`, labeled `app: pulseorder-api`) routes traffic to ready pods, while `NetworkPolicy/pulseorder-api-default-isolation` restricts ingress and egress.
* **GitOps & Observability:** Argo CD reconciles `k8s/base/` on `main` (`Synced` and `Healthy`), while `ServiceMonitor/pulseorder-api` (`release: monitoring`) enables Prometheus scraping and Grafana visualization.

## End-to-End Git -> Jenkins -> GHCR -> Argo CD -> Kubernetes Workflow

1. Changes are pushed to `main` in `mustururafi/pulseorder`.
2. Jenkins (`Jenkinsfile`) builds `ghcr.io/mustururafi/pulseorder:sha-<short-sha>` and pushes it to GHCR.
3. Jenkins updates the container image tag in `k8s/base/deployment-service-netpol.yaml` and commits/pushes back to `main`.
4. Argo CD detects the updated Git revision, reconciles resources in the `pulseorder` namespace, and reports `Synced` and `Healthy`.
5. Kubernetes rolls out pods with `/health` probes, mounts `pulseorder-data-pvc` at `/data`, reloads persisted state, and serves traffic.

## Security & DevSecOps Controls

* `readOnlyRootFilesystem: true` on the application container.
* `automountServiceAccountToken: false` to avoid unnecessary API token mounts.
* Non-root container execution (`UID 10001`) with proper ownership on `/data/pulseorder-state.json`.
* `NetworkPolicy/pulseorder-api-default-isolation` enforcing ingress/egress port boundaries.
* Immutable `sha-<short-sha>` image tags in GHCR and local secrets/env files excluded via `.gitignore`.

## Monitoring, Observability, Rollback & Disaster Recovery

* **Metrics:** `/metrics` exposes `pulseorder_orders_created_total`, `pulseorder_orders_idempotent_replays_total`, `pulseorder_outbox_events_pending`, `pulseorder_outbox_events_published_total`, `pulseorder_health_checks_total`, and `pulseorder_metrics_scrapes_total`.
* **Scraping:** `ServiceMonitor/pulseorder-api` and `Service/pulseorder-api` (`app: pulseorder-api`) feed Prometheus scrapes every `15s`, with Grafana available for dashboards and exploration.
* **Rollback & Recovery:** Rollbacks occur declaratively via Git history / Argo CD revision sync, while pod deletions recover state from `/data/pulseorder-state.json` on `pulseorder-data-pvc`.

## Key Troubleshooting & Lessons Learned

* **Pod Restart State Loss:** Pairing `readOnlyRootFilesystem: true` with a `1Gi` `ReadWriteOnce` PVC at `/data` and atomic `os.replace()` state writes preserved orders, idempotency keys, outbox events, and counters across pod restarts.
* **Dropped Prometheus Target:** Inspecting `/api/v1/status/config` and `/api/v1/targets?state=dropped` revealed a `keep` relabel rule checking `__meta_kubernetes_service_label_app` on the `Service` itself; adding `app: pulseorder-api` to `Service/pulseorder-api` moved the target into active scraping.
* **Shell Quoting & Git Rebase:** Using stdin heredocs (`@' ... '@ | kubectl.exe exec -i ...`) avoided PowerShell quote/colon escaping issues, and staging/committing before `git pull --rebase` kept pushes clean.

## Resume & Interview Summary

* **Resume Bullets:** Built and deployed PulseOrder (Python, Docker, Jenkins, GHCR, Argo CD, Kubernetes, NetworkPolicy, PVC, Prometheus, Grafana) with idempotent order/outbox handling, immutable `sha-` GitOps rollouts and rollbacks, hardened runtime security, restart-durable PVC state, and `ServiceMonitor` metrics scraping.
* **2-Minute Pitch:** Focus on end-to-end delivery from Git push through Jenkins + GHCR + Argo CD, hardened non-root / read-only rootfs execution with PVC restart durability, and Prometheus/Grafana observability.
* **5-Minute Deep-Dive:** Walk through idempotency/outbox semantics, atomic `os.replace()` persistence on `/data`, `NetworkPolicy` + `automountServiceAccountToken: false`, Git-backed rollbacks, and debugging the `Service` label relabel rule that unblocked Prometheus target scraping.

## Architecture Diagram

```mermaid
flowchart LR
    Dev["Git Push (main)"] --> Jenkins["Jenkins CI (sha-<short-sha>)"]
    Jenkins --> GHCR["GHCR (ghcr.io/mustururafi/pulseorder)"]
    Jenkins --> Git["Git Repo: main (deployment-service-netpol.yaml)"]
    ArgoCD["Argo CD (pulseorder: Synced and Healthy)"] --> Git
    ArgoCD --> K8s["Namespace: pulseorder"]
    subgraph K8s["Namespace: pulseorder"]
        NetPol["NetworkPolicy"]
        Svc["Service: pulseorder-api (app=pulseorder-api, :8080)"]
        Pod["Pod: pulseorder-api (roRootFS=true, automountSA=false)"]
        PVC["PVC: pulseorder-data-pvc (1Gi RWO -> /data)"]
        SM["ServiceMonitor: pulseorder-api (release=monitoring)"]
    end
    Svc --> Pod
    Pod --- NetPol
    Pod <--> PVC
    subgraph Mon["Namespace: monitoring"]
        Prom["Prometheus"]
        Graf["Grafana"]
    end
    SM --> Prom
    Prom --> Svc
    Prom --> Graf
```

## LinkedIn Showcase Post

Finished **PulseOrder**, an end-to-end DevOps project combining Jenkins CI, GHCR immutable `sha-` tags, Argo CD GitOps (with rollback testing), Kubernetes hardening (`readOnlyRootFilesystem: true`, `automountServiceAccountToken: false`, `NetworkPolicy`), restart-durable PVC state (`/data/pulseorder-state.json`), and Prometheus/Grafana observability via `ServiceMonitor`.

#DevOps #Kubernetes #GitOps #ArgoCD #Jenkins #Prometheus #Grafana #DevSecOps
