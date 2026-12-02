#!/usr/bin/env bash
# =============================================================================
# FX Intelligence Terminal V1.0 — local environment setup (idempotent)
#
# Creates the backend virtualenv and installs Python + frontend dependencies.
# Safe to re-run; does not require root or sudo.
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
VENV="$BACKEND/.venv"

echo "==> Backend virtualenv"
if [ ! -x "$VENV/bin/python" ]; then
    echo "    Creating venv at $VENV"
    python3 -m venv "$VENV"
fi
"$VENV/bin/pip" install --upgrade pip >/dev/null
"$VENV/bin/pip" install -r "$BACKEND/requirements.txt"

echo "==> Frontend dependencies"
cd "$FRONTEND"
if [ ! -d node_modules ]; then
    npm ci --no-audit --no-fund
else
    echo "    node_modules already present; skipping install"
fi

echo "✓ Environment ready."
