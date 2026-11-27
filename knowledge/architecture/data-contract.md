---
id: TS-KB-20261127-data-contract-proposal
title: Platform-neutral data contract
type: semantic
status: verified
created_at: 2026-11-27
updated_at: 2026-11-27
source:
  - ../../backend/app/domain/data_contract.py
  - ../../backend/tests/test_data_contract.py
  - ../../backend/tests/contract_sqlite_adapter.py
  - ../../backend/tests/test_contract_sqlite_adapter.py
  - ../../openspec/changes/define-data-contract-test-baseline/specs/observation-data-contract/spec.md
evidence:
  - "Domain contract models validate observation and collection semantics without importing SQLAlchemy or database types."
  - "Focused tests cover validation and persistence through a temporary SQLite adapter with separate SQLAlchemy metadata."
confidence: high
scope: current-project
related:
  - ./data-model-and-history.md
  - ./target-architecture.md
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

## Verified fact: Isolated SQLite test adapter

`tests/contract_sqlite_adapter.py` defines a test-owned SQLAlchemy `MetaData` and table. It persists observation JSON in the existing temporary SQLite fixture. Tests verify UTC round trips, duplicate/conflict behavior, all value states, and separation from production `Base.metadata`. The adapter is not imported by production code and does not alter application schema or stored data.

Focused verification uses the project `.venv` Python 3.13 environment. The requirements are in the [approved OpenSpec spec](../../openspec/changes/define-data-contract-test-baseline/specs/observation-data-contract/spec.md).

## Historical proposal status

This document began as a proposal on 2026-11-27. The observation and collection semantics above are now verified in code. The proposal did not approve production persistence, migrations, or provider mappings; those remain deferred.

## Deferred

- Production persistence, schema migration, and database mapping.
- Provider-specific generation of stable observation IDs.
- Metric registry, canonical unit vocabulary, and unit conversion rules.
- Source-specific quality assignment rules and provider metric mappings.
- Integration with current collectors or API schemas.
