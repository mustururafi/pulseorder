#!/usr/bin/env bash
set -euo pipefail

FLOCI_PORT="${FLOCI_PORT:-4566}"
QUEUE_NAME="${FLOCI_QUEUE_NAME:-pulseorder-orders-dev}"

echo "=== PulseOrder Phase 1: Floci Scope Check ==="
echo "Target port : ${FLOCI_PORT}"
echo "Scope queue : ${QUEUE_NAME} (dedicated to PulseOrder; existing aws-floci labs untouched)"

echo ""
echo "[1/3] Checking local listener on Floci port..."
if python3 -c "import socket, sys; s=socket.socket(); s.settimeout(1.0); r=s.connect_ex(('127.0.0.1', int(sys.argv[1]))); s.close(); sys.exit(0 if r==0 else 1)" "${FLOCI_PORT}" 2>/dev/null; then
  echo "OK: Port ${FLOCI_PORT} is listening"
else
  echo "NOT RUNNING: Port ${FLOCI_PORT} is not listening (kept stopped to preserve RAM)."
fi

echo ""
echo "[2/3] Checking running Docker containers..."
docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Status}}"

echo ""
echo "[3/3] Scope summary for PulseOrder:"
echo "- PostgreSQL handles relational orders, transactional outbox records, and idempotency keys."
echo "- Floci is scoped only for PulseOrder dedicated async order events where supported locally, without repeating completed dynamodb-lab exercises."
