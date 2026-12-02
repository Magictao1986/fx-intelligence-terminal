#!/usr/bin/env bash
# =============================================================================
# FX Intelligence Terminal V1.0 — LAN access helper
#
# Prints this machine's LAN IP and the URL other devices on the same network
# should open, and lists the firewall commands needed to allow inbound traffic.
# This script does NOT run sudo; run the firewall commands yourself if required.
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${PORT:-8000}"

# --- Detect a non-loopback LAN address ---------------------------------------
LAN_IP=""
if command -v hostname >/dev/null 2>&1; then
    LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
fi
if [ -z "$LAN_IP" ] && command -v ip >/dev/null 2>&1; then
    LAN_IP="$(ip route get 1.1.1.1 2>/dev/null | awk '{for (i=1;i<=NF;i++) if ($i=="src") print $(i+1)}')"
fi
[ -z "$LAN_IP" ] && LAN_IP="127.0.0.1"

echo "==> FX Intelligence Terminal — LAN access"
echo "    LAN IP : $LAN_IP"
echo "    URL    : http://${LAN_IP}:${PORT}/"
echo "    Health : http://${LAN_IP}:${PORT}/api/v1/health"
echo ""

# --- Listening check ----------------------------------------------------------
if command -v ss >/dev/null 2>&1; then
    if ss -ltn 2>/dev/null | grep -q ":${PORT} "; then
        echo "✓ Port ${PORT} is listening."
    else
        echo "⚠ Port ${PORT} does not appear to be listening. Start the app first:"
        echo "    bash scripts/start_local.sh"
    fi
else
    echo "ℹ  'ss' unavailable; skipping listening check."
fi

echo ""
echo "==> Firewall (run yourself; the app binds 0.0.0.0:${PORT})"
echo "    Debian/Ubuntu (ufw):"
echo "      sudo ufw allow ${PORT}/tcp"
echo "    RHEL/Fedora (firewalld):"
echo "      sudo firewall-cmd --add-port=${PORT}/tcp --permanent"
echo "      sudo firewall-cmd --reload"
echo ""
echo "==> Verify from another device:"
echo "    curl http://${LAN_IP}:${PORT}/api/v1/health"
