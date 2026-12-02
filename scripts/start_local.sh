#!/usr/bin/env bash
# =============================================================================
# FX Intelligence Terminal V1.0 — start the app locally
#
# Checks the backend virtualenv and frontend build, builds the SPA if needed,
# starts uvicorn in the background, and waits until /api/v1/health responds.
#
# Environment overrides:
#   PORT   listening port (default 8000)
#
# Idempotent; failures are visible; no sudo required.
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
VENV="$BACKEND/.venv"
RUN_DIR="$ROOT/run"
PID_FILE="$RUN_DIR/uvicorn.pid"
LOG_FILE="$RUN_DIR/app.log"

PORT="${PORT:-8000}"
HOST="0.0.0.0"

mkdir -p "$RUN_DIR"

# --- Already running? ---------------------------------------------------------
if [ -f "$PID_FILE" ]; then
    OLD_PID="$(cat "$PID_FILE")"
    if kill -0 "$OLD_PID" 2>/dev/null; then
        echo "✓ App already running (PID $OLD_PID) on port $PORT."
        echo "  Local:  http://127.0.0.1:$PORT/"
        exit 0
    fi
    rm -f "$PID_FILE"
fi

# --- Load local environment (if present) -------------------------------------
if [ -f "$ROOT/.env" ]; then
    # shellcheck disable=SC1091
    set -a && . "$ROOT/.env" && set +a
fi

# --- Ensure backend virtualenv -----------------------------------------------
if [ ! -x "$VENV/bin/python" ]; then
    echo "==> Backend venv missing; running setup_env.sh"
    bash "$ROOT/scripts/setup_env.sh"
fi

# --- Ensure frontend build ----------------------------------------------------
if [ ! -d "$ROOT/frontend/dist" ]; then
    echo "==> frontend/dist missing; building frontend"
    bash "$ROOT/scripts/build_frontend.sh"
fi

# --- Start uvicorn ------------------------------------------------------------
echo "==> Starting uvicorn on $HOST:$PORT"
# shellcheck disable=SC2086
(
    cd "$BACKEND"
    exec "$VENV/bin/python" -m uvicorn app.main:app --host "$HOST" --port "$PORT"
) >>"$LOG_FILE" 2>&1 &
APP_PID=$!
echo "$APP_PID" >"$PID_FILE"

cleanup() {
    if kill -0 "$APP_PID" 2>/dev/null; then
        kill "$APP_PID" 2>/dev/null || true
    fi
    rm -f "$PID_FILE"
}

# --- Wait for health ----------------------------------------------------------
HEALTH_URL="http://127.0.0.1:$PORT/api/v1/health"
echo "==> Waiting for health endpoint: $HEALTH_URL"

attempt=0
max_attempts=30
ready=0
while [ "$attempt" -lt "$max_attempts" ]; do
    if ! kill -0 "$APP_PID" 2>/dev/null; then
        echo "✗ Backend process exited unexpectedly. Recent log:" >&2
        tail -n 30 "$LOG_FILE" >&2 || true
        cleanup
        exit 1
    fi
    if "$VENV/bin/python" -c "
import sys, urllib.request
try:
    r = urllib.request.urlopen('$HEALTH_URL', timeout=3)
    sys.exit(0 if r.status == 200 else 1)
except Exception:
    sys.exit(1)
"; then
        ready=1
        break
    fi
    attempt=$((attempt + 1))
    sleep 1
done

if [ "$ready" -ne 1 ]; then
    echo "✗ Health check did not pass within ${max_attempts}s. Recent log:" >&2
    tail -n 30 "$LOG_FILE" >&2 || true
    cleanup
    exit 1
fi

echo "✓ App is up."
echo "  PID:      $APP_PID"
echo "  Local:    http://127.0.0.1:$PORT/"
echo "  Health:   $HEALTH_URL"
echo "  Log:      $LOG_FILE"
echo "  Stop:     bash scripts/stop.sh"
