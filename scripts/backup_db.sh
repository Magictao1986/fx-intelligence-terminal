#!/usr/bin/env bash
# =============================================================================
# FX Intelligence Terminal V1.0 — database backup
#
# SQLite: produces a consistent backup via the sqlite3 `.backup` command when
# available, otherwise copies the database file with Python (shutil). Backups
# are written to ./backups/ with a timestamped name and mode 600.
#
# PostgreSQL: relies on `pg_dump`. If the CLI is missing the script reports the
# required command instead of producing an inconsistent copy.
#
# Idempotent; no sudo required.
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
BACKUP_DIR="$ROOT/backups"
TS="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$BACKUP_DIR"

# --- Resolve DATABASE_URL -----------------------------------------------------
DB_URL="${DATABASE_URL:-}"
if [ -z "$DB_URL" ] && [ -f "$ROOT/.env" ]; then
    DB_URL="$(grep -E '^DATABASE_URL=' "$ROOT/.env" | cut -d= -f2- || true)"
fi
[ -z "$DB_URL" ] && DB_URL="sqlite:///./data/fx.db"

case "$DB_URL" in
    sqlite:///*)
        DB_PATH="${DB_URL#sqlite:///}"
        # Resolve relative paths against the backend working directory.
        case "$DB_PATH" in
            /*) ;;
            *)  DB_PATH="$BACKEND/$DB_PATH" ;;
        esac

        if [ ! -f "$DB_PATH" ]; then
            echo "✗ SQLite database not found at $DB_PATH" >&2
            exit 1
        fi

        BACKUP_FILE="$BACKUP_DIR/fx-${TS}.db"

        if command -v sqlite3 >/dev/null 2>&1; then
            echo "==> Backing up SQLite (sqlite3 .backup) → $BACKUP_FILE"
            sqlite3 "$DB_PATH" ".backup '$BACKUP_FILE'"
        else
            echo "==> sqlite3 CLI unavailable; copying file with Python"
            "$BACKEND/.venv/bin/python" - "$DB_PATH" "$BACKUP_FILE" <<'PY'
import shutil, sys
src, dst = sys.argv[1], sys.argv[2]
shutil.copy2(src, dst)
PY
        fi

        chmod 600 "$BACKUP_FILE"
        echo "✓ Backup complete: $BACKUP_FILE"
        ;;

    postgresql://* | postgresql+psycopg2://* | postgres://*)
        if ! command -v pg_dump >/dev/null 2>&1; then
            echo "✗ PostgreSQL backup requires 'pg_dump' (postgresql-client), which is not installed." >&2
            echo "  Install it, then run:" >&2
            echo "    pg_dump \"$DB_URL\" > $BACKUP_DIR/fx-${TS}.sql" >&2
            exit 1
        fi
        BACKUP_FILE="$BACKUP_DIR/fx-${TS}.sql"
        echo "==> Dumping PostgreSQL → $BACKUP_FILE"
        pg_dump "$DB_URL" > "$BACKUP_FILE"
        chmod 600 "$BACKUP_FILE"
        echo "✓ Backup complete: $BACKUP_FILE"
        ;;

    *)
        echo "✗ Unsupported DATABASE_URL scheme: $DB_URL" >&2
        exit 1
        ;;
esac
