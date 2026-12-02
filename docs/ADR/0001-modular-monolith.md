# ADR-0001 — Modular monolith instead of microservices

* Status: Accepted
* Date: 2026-12-02
* Deciders: A0

## Context
V1.0 must run on a single 2 vCPU / 4 GB host, be started with one command, be reachable from the
LAN, and be developed by parallel agents within one delivery cycle. The workload is a read-heavy
analytics dashboard with a small write path (watchlist, workspaces) and a periodic ingest job.

## Decision
Build one FastAPI application that serves REST, WebSocket and the built frontend, with strict
internal module boundaries (`api/`, `services/`, `providers/`, `quant/`, `db/`). No service mesh,
no broker, no separate frontend server in production.

## Consequences
* One process, one port (`8000`), trivial local/LAN deployment and Docker Compose.
* Module boundaries are enforced by file ownership + interface contracts, not by the network.
* Scaling out later means moving `services/` behind a queue; the provider and quant layers are
  already isolated and reusable.
* Risk: a crash takes down API and UI together — mitigated by provider-level timeout/retry/health
  so that no single upstream feed can block the event loop.

## Alternatives rejected
* Microservices + Redis/Kafka: operational cost and failure surface far exceed V1.0 needs.
* Static SPA + separate API origin: forces CORS, two ports, two deploy units, LAN firewall issues.
