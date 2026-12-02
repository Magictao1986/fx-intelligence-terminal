#!/usr/bin/env bash
# =============================================================================
# FX Intelligence Terminal V1.0 — stop the locally running app
#
# Reads the PID recorded by start_local.sh and terminates the uvicorn process.
# Idempotent; no sudo required.
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$ROOT/run"
PID_FILE="$RUN_DIR/uvicorn.pid"

if [ ! -f "$PID_FILE" ]; then
    echo "✓ No PID file found; app does not appear to be running locally."
    exit 0
fi

PID="$(cat "$PID_FILE")"

if ! kill -0 "$PID" 2>/dev/null; then
    echo "✓ Process $PID is not running; cleaning up PID file."
    rm -f "$PID_FILE"
    exit 0
fi

echo "==> Stopping app (PID $PID)"
kill "$PID"

# Give the process a moment to shut down gracefully, then force if needed.
for _ in 1 2 3 4 5; do
    if ! kill -0 "$PID" 2>/dev/null; then
        break
    fi
    sleep 1
done

if kill -0 "$PID" 2>/dev/null; then
    echo "    Graceful stop timed out; sending SIGKILL"
    kill -9 "$PID" || true
fi

rm -f "$PID_FILE"
echo "✓ App stopped."
