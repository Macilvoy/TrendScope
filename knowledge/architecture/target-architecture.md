---
id: TS-KB-20261127-target-architecture
title: Target architecture proposal
type: semantic
status: proposal
created_at: 2026-11-27
updated_at: 2026-11-27
source:
  - ../../ARCHITECTURE.md
  - ../../ROADMAP.md
  - ../../AGENTS.md
evidence:
  - "ARCHITECTURE.md labels PostgreSQL, DuckDB/Parquet, service boundaries, analytics, and AI interfaces as planned target components."
confidence: high
scope: project
related:
  - ./current-implementation.md
  - ./data-contract.md
  - ./collection-pipeline.md
  - ./data-model-and-history.md
supersedes: []
---

## Proposal (not an approved detailed design)

The documented target keeps the React UI on a typed local API boundary. FastAPI routers validate requests/responses and delegate business rules to application services. Services should not depend on UI concerns or provider-specific response shapes. Provider-specific requests, credentials, and parsing belong in independent adapters.

PostgreSQL is proposed as the source of truth for canonical entities, provider references, collection runs, normalized observations, provenance, and user configuration. SQLAlchemy and Alembic are the planned schema/migration tools. No database migration, exact table design, identity algorithm, or SQLite import strategy is approved by this document.

DuckDB and Parquet are proposed for derived analytical/history workloads and reproducible exports. They must have a versioned schema and rebuild path from primary records. Failures in derived storage should not corrupt primary data.

Deterministic local services are proposed for ranks, growth, breakout signals, topics, matches, and comparisons. Results should expose their input window, method/version, provenance, quality label, freshness, and coverage. AI is optional and must not overwrite measured observations or be presented as verified fact. No local LLM is required.

## Planned data flow

1. Scheduler or user action requests collection.
2. Orchestration calls a provider adapter and records run/item outcomes.
3. Adapter output is validated and normalized with source, observation time, units, and quality.
4. Primary storage keeps canonical records and append-only observations.
5. Derived DuckDB/Parquet outputs are refreshed and remain rebuildable.
6. API services expose results and their provenance/freshness to the UI.

The detailed concepts to resolve before implementation are listed in [data contract](data-contract.md). Current code is documented separately in [current implementation](current-implementation.md).
