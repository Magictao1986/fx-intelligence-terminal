# ADR-0002 — SQLite by default, PostgreSQL-ready

* Status: Accepted
* Date: 2026-12-02
* Deciders: A0

## Context
The brief prefers PostgreSQL, but V1.0 must start with zero external services and zero cost, and
the target host has no Docker daemon available in the build environment. Watchlist/workspace data
must survive restarts. The schema is small (17 tables), single-writer, read-dominated.

## Decision
Use SQLAlchemy 2.0 ORM with a URL-driven engine. Default `DATABASE_URL=sqlite:///./data/fx.db`
(WAL mode, `check_same_thread=False`). `docker-compose.yml` ships a `postgres:16` service and sets
`DATABASE_URL=postgresql+psycopg://...`. No raw SQL, only ORM/parameterised statements, so both
backends behave identically. JSON columns use `SQLAlchemy JSON` (portable), never SQLite-specific
functions; UTC datetimes stored as timezone-aware values.

## Consequences
* `uvicorn app.main:app` works with no database server; restarts preserve workspaces/watchlists.
* PostgreSQL switch = one env var; documented in `docs/DEPLOYMENT.md`.
* Timestamps are normalised to UTC in the application layer before persisting.
* Risk: SQLite single-writer contention under concurrent ingest — mitigated by batching writes and
  keeping ingest serialised in one APScheduler job.

## Alternatives rejected
* PostgreSQL-as-default: breaks "start with zero services" and could not be verified here.
* Flat files / JSON store: no transactional guarantees for workspace saves, poor query ergonomics.
