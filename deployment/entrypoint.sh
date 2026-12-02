#!/usr/bin/env bash
# =============================================================================
# FX Intelligence Terminal V1.0 — container entrypoint
#
# Ensures the persisted data directory exists and has correct ownership, then
# execs the container command (default: uvicorn on 0.0.0.0:8000).
# Idempotent; does not require root or sudo.
# =============================================================================
set -euo pipefail

DATA_DIR="/app/backend/data"

# Create the data directory if missing. The non-root runtime user already owns
# /app, so no chown is required here.
mkdir -p "${DATA_DIR}"

# Hand over to the main process, replacing the entrypoint shell.
exec "$@"
