# TrendScope Architecture Overview

This file is a concise map. It intentionally separates verified implementation from proposed target architecture.

## Verified current implementation

TrendScope is a local browser-based prototype. A React/TypeScript/Vite frontend calls a FastAPI backend; SQLAlchemy persists to a project-local SQLite database; Roblox and Fortnite collector adapters feed a shared collection service; APScheduler runs interval jobs in the API process. API routes currently live in `backend/app/main.py`. The native desktop shell, analytical store, and most product modules are absent.

See [current implementation](knowledge/architecture/current-implementation.md), [data model and history behavior](knowledge/architecture/data-model-and-history.md), [collection pipeline](knowledge/architecture/collection-pipeline.md), and [platform adapters](knowledge/architecture/platform-adapters.md).

## Proposed target architecture

The documented target separates UI, typed local API, application services, provider adapters, primary records, and derived analytics. PostgreSQL is proposed as the primary store; DuckDB/Parquet are proposed as rebuildable analytical/history outputs. These components are not wired into the current application.

See [target architecture](knowledge/architecture/target-architecture.md) and [proposed data contract](knowledge/architecture/data-contract.md). These documents describe proposals and constraints, not approved detailed schema or migration decisions.

## Authority and freshness

Implementation claims must be checked against source. Current status is summarized in [CURRENT_STATUS.md](CURRENT_STATUS.md); proposed work belongs in [ROADMAP.md](ROADMAP.md). Canonical Markdown and source code outrank Hindsight or stale summaries.
