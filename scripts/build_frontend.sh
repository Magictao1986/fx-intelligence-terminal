#!/usr/bin/env bash
# =============================================================================
# FX Intelligence Terminal V1.0 — build the frontend SPA
#
# Installs frontend dependencies (if missing) and runs `npm run build`, placing
# output in frontend/dist. Idempotent; no sudo required.
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FRONTEND="$ROOT/frontend"

cd "$FRONTEND"

if [ ! -d node_modules ]; then
    echo "==> Installing frontend dependencies"
    npm ci --no-audit --no-fund
fi

echo "==> Building frontend (vite build)"
npm run build

if [ ! -d "$FRONTEND/dist" ]; then
    echo "✗ Build finished but frontend/dist is missing." >&2
    exit 1
fi

echo "✓ Frontend built: $FRONTEND/dist"
