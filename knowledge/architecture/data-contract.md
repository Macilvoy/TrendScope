---
id: TS-KB-20261127-data-contract-proposal
title: Platform-neutral data contract
type: semantic
status: verified
created_at: 2026-11-27
updated_at: 2026-12-08
source:
  - ../../backend/app/collectors/observation_mapping.py
  - ../../backend/app/collectors/service.py
  - ../../backend/app/collectors/roblox.py
  - ../../backend/app/collectors/fortnite.py
  - ../../backend/app/domain/data_contract.py
  - ../../backend/app/observations/models.py
  - ../../backend/app/observations/repository.py
  - ../../backend/migrations/versions/20261128_01_observation_tables.py
  - ../../backend/tests/test_observation_mapping.py
  - ../../backend/tests/test_collector_failures.py
  - ../../backend/tests/test_collection_pipeline.py
  - ../../backend/tests/test_data_contract.py
  - ../../backend/tests/test_observation_repository.py
  - ../../backend/tests/test_migrations.py
  - ../../backend/tests/contract_sqlite_adapter.py
  - ../../backend/tests/test_contract_sqlite_adapter.py
  - ../../openspec/specs/observation-data-contract/spec.md
  - ../../openspec/specs/collector-observation-mapping/spec.md
  - ../../openspec/specs/observation-persistence/spec.md
evidence:
  - "Domain contract models validate observation and collection semantics without importing SQLAlchemy or database types."
  - "A standalone mapper converts normalized Roblox and Fortnite metrics and explicit collection failures into domain contracts without importing SQLAlchemy."
  - "Focused tests cover validation and persistence through a temporary SQLite adapter with separate SQLAlchemy metadata."
  - "ObservationRepository persists observations and outcomes through SQLAlchemy models created by an Alembic migration; tests apply the migration to temporary databases."
  - "Full backend suite passed 86/86 on 2026-12-08 with the production database at Alembic revision 20261128_01."
confidence: high
scope: current-project
related:
  - ./data-model-and-history.md
  - ./target-architecture.md
  - ../../openspec/specs/collector-observation-mapping/spec.md
supersedes: []
---

## Verified fact: Domain contracts

The backend defines database- and ORM-independent `Observation`, `CollectionOutcome`, and `CollectionFailure` contracts in `app.domain.data_contract`. Domain code imports no SQLAlchemy types or database sessions. Validation uses the project's existing Pydantic dependency.

### Observation identity and provenance

- `observation_id` is required, non-empty, and caller-supplied. The domain does not generate IDs or enforce global uniqueness by itself.
- `provider_entity_id` is a required opaque string. Validation does not trim, case-fold, or parse it.
- Platform, metric key, unit, source, and collection ID are required. Platform and provider entity identity remain separate.
- Source reference and raw payload are optional. Raw payload is retained as a string.
- `compare_observation_delivery()` compares validated JSON fields. Same ID and same fields is a duplicate. Same ID with any different field is a conflict. Different IDs are distinct.

### Time and metric semantics

- `observed_at` is optional source-reported metric time. `processed_at` is required normalization time.
- Collection outcomes have `started_at`; running outcomes have no `completed_at`. Finished outcomes require a `completed_at` no earlier than `started_at`.
- Present timestamps must have zero UTC offset. Contracts normalize them to `datetime.timezone.utc`. Naive and non-zero-offset timestamps fail validation.
- Unit is a required non-empty canonical string with no surrounding whitespace. `unitless` represents a metric without a unit. No unit registry or conversion is implemented.
- Observed values require quality: `measured`, `estimated`, `derived`, or `ai_generated`.

### Value states and validation

`observed` carries a finite numeric value, including zero. `missing` means the source omitted a value. `unavailable` means the source explicitly could not provide it. `invalid` means supplied input failed validation. Non-observed states carry no numeric value; invalid state may include diagnostic text.

Numeric validation rejects booleans, numeric strings, NaN, and infinity instead of coercing them. Invalid source values must be represented explicitly as `invalid`; validation errors are not silently converted into observations.

### Collection lifecycle

Collection statuses are `running`, `success`, `partial`, and `failed`. Running outcomes have no completion time or failures. Finished outcomes require completion time. Partial and failed outcomes require request- or item-scoped failure details. `finish()` only transitions a running outcome to a finished status.

## Verified fact: Normalized collector mapping

`app.collectors.observation_mapping` maps `NormalizedGame` results into `Observation` records. It has no SQLAlchemy import. `app.collectors.service` uses these records to project metrics into the existing `GameSnapshot` columns and persists them through `app.observations.repository.ObservationRepository`.

- Roblox maps `ccu` to players and maps `visits`, `favorites`, `likes`, and `dislikes` to counts.
- Fortnite maps `peak_ccu` to players; play-time metrics to `minutes` or `minutes/player`; and `plays`, `favorites`, `unique_players`, and `recommendations` to counts. The collector currently exposes recommendations under `likes`; the mapper restores the canonical `recommendations` key by platform.
- Callers supply expected metric keys. A returned `None` or absent expected key becomes `missing`. Numeric zero stays `observed`; booleans, strings, and non-finite numbers become `invalid`. The mapper does not infer `unavailable` without a provider signal.
- UUID5 IDs derive from collection ID, platform, provider entity ID, and canonical metric key. Replaying the same immutable input and context yields the same observation IDs. A new collection ID yields distinct IDs.
- Source-reported metric timestamps are not present in `NormalizedGame`, so `observed_at` stays absent. The supplied processing time becomes `processed_at`. Direct numeric provider values use quality `measured`; raw payload is omitted.
- The outcome builder uses explicit successful-item counts and supplied request/item failures. No failures yields `success`; failures with successful items yield `partial`; failures with no successful items yield `failed`.

Roblox discovery-query, favorites, and votes HTTP failures and Fortnite 24-hour metrics HTTP failures are retained as structured collector failures. Scheduled collection passes them to the outcome builder and stores details in the existing `CollectorRun.error` field. Partial runs use `CollectorRun.status = "partial"`; fully failed runs keep legacy status `"error"`. Manual refresh logs failures and keeps its existing response shape.

## Verified fact: Isolated SQLite test adapter

`tests/contract_sqlite_adapter.py` defines a test-owned SQLAlchemy `MetaData` and table. It persists observation JSON in the existing temporary SQLite fixture. Tests verify UTC round trips, duplicate/conflict behavior, all value states, and separation from production `Base.metadata`. The adapter is not imported by production code and does not alter application schema or stored data.

Focused verification uses the project `.venv` Python 3.13 environment. The contract is defined in the [main OpenSpec spec](../../openspec/specs/observation-data-contract/spec.md). The original implementation plan is [archived](../../openspec/changes/archive/2026-11-27-define-data-contract-test-baseline/proposal.md).

## Verified fact: Production observation persistence

`app.observations.models` defines `ObservationRecord` and `CollectionOutcomeRecord`, registered in the application `Base.metadata`. The tables `observations` and `collection_outcomes` are created by the initial Alembic migration `20261128_01` in `backend/migrations/`. The migration is idempotent for tables pre-created by `create_all()`, and its downgrade is a deliberate no-op to protect stored history. See `backend/MIGRATIONS_README.md`.

`ObservationRepository.save_observations()` stores each observation with `INSERT OR IGNORE`, reads back ignored rows, compares contract fields, and raises a domain conflict error on mismatch. It stores the `CollectionOutcome` in the same session. Duplicate delivery is an idempotent no-op; conflicting delivery preserves the original record.

The collection service persists mapped observations and the outcome after each collection cycle, in both the scheduled loop and the manual refresh path. Persistence failures log at ERROR level and do not stop collection. Focused tests apply the Alembic migration to temporary SQLite databases. The full backend suite passed 86/86 on 2026-12-08. The production database is at revision `20261128_01`. The persistence contract is defined in the [observation-persistence spec](../../openspec/specs/observation-persistence/spec.md). The implementation is [archived](../../openspec/changes/archive/2026-12-08-persist-observations-alembic/proposal.md).

## Historical proposal status

This document began as a proposal on 2026-11-27. Observation and collection semantics, the initial mappings, production persistence, and the Alembic migration are now verified in code. API exposure of stored observations remains deferred.

## Deferred

- Exposing stored observations through API schemas.
- Complete metric registry, canonical unit vocabulary, and unit conversion rules.
- Source-specific quality rules beyond the initial measured classification.

