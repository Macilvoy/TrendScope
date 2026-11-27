# Design

## Context

See proposal.md for motivation. Current `GameSnapshot` uses hourly collection timestamps for duplicate checks. This change defines domain semantics only; production persistence and collection integration remain out of scope.

## Goals / Non-Goals

**Goals:**

- Define database- and ORM-independent observation and collection outcome types.
- Make duplicate, timestamp, unit, quality, provenance, and value-state rules testable.
- Use SQLite only through an isolated persistence-test adapter.

**Non-Goals:**

- Add production tables, migrations, or persistence code.
- Change production collectors, APIs, providers, dependencies, or frontend behavior.
- Define provider-specific ID generation or metric mappings.

## Decisions

- Keep domain contracts in plain domain types with validation and serialization. They MUST NOT import SQLAlchemy, database sessions, or storage adapters. Reuse existing Pydantic support; add no dependency.
- Require a caller-supplied opaque `observation_id`. The same ID and identical validated contract fields, including optional fields, is an idempotent duplicate. Any field difference under the same ID is a conflict and cannot replace the original. Distinct IDs remain separate even when entity, metric, and timestamps match.
- Keep `observed_at` as optional source-reported metric time; never substitute collection or processing time. Require `processed_at` as normalization time. Collection outcomes require `started_at` and gain `completed_at` when the run ends. Every present timestamp is timezone-aware UTC.
- Store unit as a required canonical string. Use literal `unitless` for metrics without a unit. Do not introduce a unit library or conversion layer.
- Require a quality classification only when value state is `observed`. Require platform, provider entity ID, metric key, source, collection ID, and unit as provenance/identity context. Source reference and raw payload are optional.
- Use four value states: `observed` with a numeric value including zero; `missing` when source omits it; `unavailable` when source explicitly cannot provide it; and `invalid` when supplied input fails validation. Non-observed states have no numeric value. Invalid input may retain diagnostic text.
- Keep collection outcome fields separate from observation fields. Use statuses `running`, `success`, `partial`, and `failed`; only a finished outcome has `completed_at`. Partial status retains errors without discarding successful observations.
- Put the SQLite test adapter entirely under tests. Use a test-owned SQLAlchemy metadata/table and the existing temporary SQLite fixture. Test UTC serialization and unique identity behavior there. The domain module imports no adapter or ORM types, and production metadata remains untouched.

Alternatives considered:

- Timestamp-based identity reproduces hourly collisions and fails to distinguish distinct observations.
- A database-generated identity would couple the domain contract to persistence. Caller-supplied identity keeps the contract portable.
- Reusing production `Base.metadata` for tests risks creating or changing production schema. A test-owned table proves the storage mapping without modifying production metadata.
- Treating all non-values as null loses the distinction between omission, explicit unavailability, and invalid input.

## Risks / Trade-offs

- Caller-supplied IDs define equality but not how a provider adapter generates stable IDs. Resolve source-specific ID derivation when provider mapping is designed; this change tests contract semantics only.
- Unit strings require canonical spelling from each metric definition. This change does not define a registry or conversion rules.
- SQLite datetime handling may drop timezone metadata. The test adapter must serialize UTC instants explicitly and verify the decoded instant, without changing domain timestamp semantics.

## Migration Plan

No production schema migration or data conversion occurs. SQLite use is limited to temporary contract tests. Any future production persistence change requires separate approval and the project's backup, copy-test, and validation safeguards.
