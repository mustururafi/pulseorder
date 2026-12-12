import hashlib
import json
import os
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

START_TIME = time.time()
ORDERS = {}
IDEMPOTENCY_RECORDS = {}
OUTBOX_EVENTS = []
PROCESSED_EVENT_IDS = set()
METRICS = {
    "orders_created_total": 0,
    "orders_idempotent_replays_total": 0,
    "outbox_events_pending": 0,
    "outbox_events_published_total": 0,
    "health_checks_total": 0,
    "metrics_scrapes_total": 0,
}


STATE_DIR = os.environ.get("PULSEORDER_DATA_DIR", "/data" if os.path.isdir("/data") else "/tmp")
STATE_FILE = os.path.join(STATE_DIR, "pulseorder-state.json")


def _load_state():
    if not os.path.exists(STATE_FILE):
        return
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return
    ORDERS.clear()
    ORDERS.update(data.get("orders", {}))
    IDEMPOTENCY_RECORDS.clear()
    IDEMPOTENCY_RECORDS.update(data.get("idempotency_records", {}))
    OUTBOX_EVENTS.clear()
    OUTBOX_EVENTS.extend(data.get("outbox_events", []))
    PROCESSED_EVENT_IDS.clear()
    PROCESSED_EVENT_IDS.update(data.get("processed_event_ids", []))
    for k in ("orders_created_total", "orders_idempotent_replays_total", "outbox_events_published_total"):
        if k in data.get("metrics", {}):
            METRICS[k] = data["metrics"][k]


def _save_state():
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp_path = f"{STATE_FILE}.tmp.{os.getpid()}"
    payload = {
        "orders": ORDERS,
        "idempotency_records": IDEMPOTENCY_RECORDS,
        "outbox_events": OUTBOX_EVENTS,
        "processed_event_ids": sorted(PROCESSED_EVENT_IDS),
        "metrics": {
            "orders_created_total": METRICS["orders_created_total"],
            "orders_idempotent_replays_total": METRICS["orders_idempotent_replays_total"],
            "outbox_events_published_total": METRICS["outbox_events_published_total"],
        },
    }
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    os.replace(tmp_path, STATE_FILE)


_load_state()


def render_prometheus_metrics():
    pending_count = sum(1 for evt in OUTBOX_EVENTS if evt["status"] == "PENDING")
    METRICS["outbox_events_pending"] = pending_count
    uptime_seconds = round(time.time() - START_TIME, 2)
    lines = [
        "# HELP pulseorder_uptime_seconds Process uptime in seconds.",
        "# TYPE pulseorder_uptime_seconds gauge",
        f"pulseorder_uptime_seconds {uptime_seconds}",
        "# HELP pulseorder_orders_created_total Total new orders persisted.",
        "# TYPE pulseorder_orders_created_total counter",
        f"pulseorder_orders_created_total {METRICS['orders_created_total']}",
        "# HELP pulseorder_orders_idempotent_replays_total Total duplicate idempotent order requests replayed.",
        "# TYPE pulseorder_orders_idempotent_replays_total counter",
        f"pulseorder_orders_idempotent_replays_total {METRICS['orders_idempotent_replays_total']}",
        "# HELP pulseorder_outbox_events_pending Current pending transactional outbox events.",
        "# TYPE pulseorder_outbox_events_pending gauge",
        f"pulseorder_outbox_events_pending {METRICS['outbox_events_pending']}",
        "# HELP pulseorder_outbox_events_published_total Total transactional outbox events marked published.",
        "# TYPE pulseorder_outbox_events_published_total counter",
        f"pulseorder_outbox_events_published_total {METRICS['outbox_events_published_total']}",
        "# HELP pulseorder_health_checks_total Total /health endpoint requests.",
        "# TYPE pulseorder_health_checks_total counter",
        f"pulseorder_health_checks_total {METRICS['health_checks_total']}",
        "# HELP pulseorder_metrics_scrapes_total Total /metrics scrape requests.",
        "# TYPE pulseorder_metrics_scrapes_total counter",
        f"pulseorder_metrics_scrapes_total {METRICS['metrics_scrapes_total']}",
    ]
    return "\n".join(lines) + "\n"


class PulseOrderHandler(BaseHTTPRequestHandler):
    def _send_json(self, status_code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, status_code, text, content_type="text/plain; version=0.0.4; charset=utf-8"):
        body = text.encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            METRICS["health_checks_total"] += 1
            self._send_json(200, {"status": "ok", "service": "pulseorder-phase1"})
            return
        if self.path == "/metrics":
            METRICS["metrics_scrapes_total"] += 1
            self._send_text(200, render_prometheus_metrics())
            return
        if self.path == "/orders":
            self._send_json(200, {"orders": list(ORDERS.values()), "outbox_events": OUTBOX_EVENTS})
            return
        self._send_json(404, {"error": "not_found"})

    def do_POST(self):
        if self.path == "/orders":
            content_len = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_len)
            try:
                data = json.loads(raw_body.decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid_json"})
                return

            idem_key = self.headers.get("Idempotency-Key") or data.get("idempotency_key")
            customer_id = data.get("customer_id")
            item_sku = data.get("item_sku")
            quantity = data.get("quantity", 1)

            if not idem_key or not customer_id or not item_sku or int(quantity) <= 0:
                self._send_json(400, {"error": "missing_or_invalid_fields"})
                return

            payload_hash = hashlib.sha256(
                json.dumps({"customer_id": customer_id, "item_sku": item_sku, "quantity": int(quantity)}, sort_keys=True).encode("utf-8")
            ).hexdigest()

            if idem_key in IDEMPOTENCY_RECORDS:
                existing = IDEMPOTENCY_RECORDS[idem_key]
                if existing["request_hash"] != payload_hash:
                    self._send_json(409, {"error": "idempotency_key_payload_mismatch"})
                    return
                METRICS["orders_idempotent_replays_total"] += 1
                _save_state()
                self._send_json(200, {"idempotent_replay": True, "order": ORDERS[existing["order_id"]]})
                return

            order_id = f"ord-{uuid.uuid4().hex[:12]}"
            event_id = f"evt-{uuid.uuid4().hex[:12]}"
            order = {
                "order_id": order_id,
                "idempotency_key": idem_key,
                "customer_id": customer_id,
                "item_sku": item_sku,
                "quantity": int(quantity),
                "status": "PENDING",
            }
            outbox_event = {
                "event_id": event_id,
                "aggregate_id": order_id,
                "event_type": "OrderCreated",
                "payload": order,
                "status": "PENDING",
            }

            IDEMPOTENCY_RECORDS[idem_key] = {"order_id": order_id, "request_hash": payload_hash}
            ORDERS[order_id] = order
            OUTBOX_EVENTS.append(outbox_event)
            METRICS["orders_created_total"] += 1
            _save_state()
            self._send_json(201, {"idempotent_replay": False, "order": order, "outbox_event": outbox_event})
            return

        if self.path == "/outbox/dispatch-sim":
            dispatched = []
            for evt in OUTBOX_EVENTS:
                if evt["status"] == "PENDING":
                    if evt["event_id"] in PROCESSED_EVENT_IDS:
                        evt["status"] = "PUBLISHED"
                        continue
                    PROCESSED_EVENT_IDS.add(evt["event_id"])
                    evt["status"] = "PUBLISHED"
                    METRICS["outbox_events_published_total"] += 1
                    dispatched.append(evt["event_id"])
            _save_state()
            self._send_json(200, {"dispatched_event_ids": dispatched, "processed_count": len(PROCESSED_EVENT_IDS)})
            return

        self._send_json(404, {"error": "not_found"})

    def log_message(self, format, *args):
        return


def main():
    port = int(os.environ.get("PORT", "8080"))
    host = os.environ.get("HOST", "0.0.0.0")
    server = ThreadingHTTPServer((host, port), PulseOrderHandler)
    print(f"PulseOrder Phase 1 server listening on {host}:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
