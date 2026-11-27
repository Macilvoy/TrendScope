---
id: TS-KB-20261127-local-operations
title: Local runtime and operations boundaries
type: semantic
status: verified
created_at: 2026-11-27
updated_at: 2026-11-27
source:
  - ../../backend/app/config.py
  - ../../backend/app/database.py
  - ../../backend/app/main.py
  - ../../backend/app/scheduler.py
  - ../../README.md
confidence: high
scope: current-project
related:
  - ./current-implementation.md
  - ./collection-pipeline.md
  - ../observations/2026-11-26-project-inspection.md
supersedes: []
---

## Verified current behavior

TrendScope is configured as a local Windows browser application. API settings default to `127.0.0.1:8000`; frontend CORS defaults to the two localhost Vite origins. The SQLite URL is project-relative and resolves under `data/database/trendscope.db`. SQLite connections enable WAL, foreign keys, and a five-second busy timeout.

`create_app()` supports an injected engine, optional table creation, and optional scheduler lifecycle. The production app uses configured settings; test fixtures use temporary SQLite databases and disable scheduled side effects. Startup table creation uses SQLAlchemy metadata, not migrations.

`start.bat` launches Uvicorn and Vite in separate console windows and opens a browser app window where available. It is not a native desktop shell. See [README.md](../../README.md) for the concise local start instructions.

## Security and operational limits

The service has no authentication/authorization layer and is intended for loopback use. Do not expose it to a network without an explicit security design. The in-process scheduler is not durable across restarts; multiple API worker processes can create duplicate scheduled activity. No live health check or provider request was run during the 2026-11-27 documentation inspection.

## Hindsight boundary

Hindsight is an optional retrieval service, not a TrendScope application database or service dependency. Its own storage/deployment details belong to the Hindsight installation, not this application architecture. See [Hindsight usage policy](../HINDSIGHT.md); verify any runtime configuration separately rather than inferring it from this project document.
