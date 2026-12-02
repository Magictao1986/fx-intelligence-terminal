# =============================================================================
# FX Intelligence Terminal V1.0 — Makefile
#
# Common local / container tasks. Run `make help` for the target list.
# No sudo is required; container targets degrade gracefully when Docker is
# absent.
# =============================================================================

SHELL := /bin/bash
ROOT  := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
BACKEND := $(ROOT)backend
FRONTEND := $(ROOT)frontend
VENV_PY  := $(BACKEND)/.venv/bin/python

# Default port (override with `make run PORT=8011`).
PORT ?= 8000

.PHONY: help setup install dev build run test test-backend test-frontend lint clean docker-up docker-down backup

help: ## Show this help message
	@echo "FX Intelligence Terminal V1.0 — available targets:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "Environment overrides: PORT=$(PORT)"

## --- Environment setup -------------------------------------------------------

setup: ## Create venv and install backend + frontend dependencies
	@bash $(ROOT)scripts/setup_env.sh

install: setup ## Alias for `make setup`

## --- Development -------------------------------------------------------------

dev: ## Run backend with auto-reload (frontend dev server runs separately)
	cd $(BACKEND) && $(VENV_PY) -m uvicorn app.main:app --host 0.0.0.0 --port $(PORT) --reload

build: ## Build the frontend SPA into frontend/dist
	@bash $(ROOT)scripts/build_frontend.sh

run: ## Start the app via scripts/start_local.sh (waits for health)
	@bash $(ROOT)scripts/start_local.sh

## --- Testing -----------------------------------------------------------------

test: test-backend test-frontend ## Run all tests

test-backend: ## Run backend pytest suite
	cd $(BACKEND) && $(VENV_PY) -m pytest -q

test-frontend: ## Run frontend vitest suite
	cd $(FRONTEND) && npm test

## --- Lint / static checks ----------------------------------------------------

lint: ## Type-check frontend and byte-compile backend
	@echo "→ Frontend type-check (tsc --noEmit)"
	cd $(FRONTEND) && npx tsc --noEmit
	@echo "→ Backend byte-compile"
	cd $(BACKEND) && $(VENV_PY) -m compileall -q app

## --- Cleanup -----------------------------------------------------------------

clean: ## Remove build artifacts and caches (keeps data/ and .env)
	@echo "→ Removing frontend/dist"
	rm -rf $(FRONTEND)/dist
	@echo "→ Removing Python caches"
	find $(BACKEND) -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf $(BACKEND)/.pytest_cache
	@echo "→ Removing local logs"
	find $(ROOT) -maxdepth 3 -name '*.log' -delete
	@echo "✓ Clean complete (data/ and .env preserved)"

## --- Docker Compose ----------------------------------------------------------

docker-up: ## Build and start the compose stack (default SQLite profile)
	@command -v docker >/dev/null 2>&1 || { echo "✗ 本机未安装 docker，无法启动容器。详见 docs/DEPLOYMENT.md。"; exit 1; }
	docker compose up --build

docker-down: ## Stop and remove the compose stack
	@command -v docker >/dev/null 2>&1 || { echo "✗ 本机未安装 docker。"; exit 1; }
	docker compose down

## --- Backup ------------------------------------------------------------------

backup: ## Back up the SQLite database with a timestamped filename
	@bash $(ROOT)scripts/backup_db.sh
