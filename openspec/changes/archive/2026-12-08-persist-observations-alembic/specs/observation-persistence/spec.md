# observation-persistence Specification

## Purpose

Define the production storage contract for normalized observation records and collection outcomes, enforcing idempotent delivery, conflict rejection, and append-only history.

## ADDED Requirements

### Requirement: Observations are written with idempotent delivery and conflict rejection

An `ObservationRepository` MUST accept `Observation` records for storage. Writing an observation with an `observation_id` that does not yet exist in storage MUST persist all contract fields. Writing with an existing `observation_id` and identical contract fields (including optional fields) MUST succeed as an idempotent no-op. Writing with an existing `observation_id` but any different contract field MUST be rejected; the original record MUST remain unchanged.

#### Scenario: New observation is stored
- **WHEN** an observation with a new `observation_id` is written
- **THEN** all contract fields are persisted and the observation is retrievable by its ID

#### Scenario: Same observation delivered twice is a no-op
- **WHEN** an observation with an existing ID and identical payload is written again
- **THEN** the write succeeds silently and the stored record is unchanged

#### Scenario: Conflicting observation is rejected
- **WHEN** an observation arrives with an existing ID but a changed field
- **THEN** the write raises a conflict error and the original record is preserved

### Requirement: Observation history is append-only

Stored observations MUST NOT be updated or deleted through the normal collection path. The repository MUST NOT replace or overwrite an existing observation on re-delivery.

#### Scenario: Collection re-runs do not overwrite stored observations
- **WHEN** a collection run produces observations whose IDs already exist in storage
- **THEN** matching IDs are treated as duplicates; no stored observation is replaced or removed

### Requirement: Collection outcomes are stored with lifecycle fields

The repository MUST persist `CollectionOutcome` records with collection ID, platform, source, `started_at`, `completed_at`, status, and failure details. A collection outcome MUST be associated with its observations by collection ID.

#### Scenario: Partial collection outcome is stored
- **WHEN** a collection outcome with partial status and failure details is written
- **THEN** status, `completed_at`, and failure details are all persisted

#### Scenario: Running outcome is stored without completion time
- **WHEN** a running collection outcome is written
- **THEN** it is persisted with no `completed_at`

### Requirement: Repository is wired into collection service

The production collection service MUST call the observation repository after each successful mapping call. Each collection cycle MUST persist the mapped observations and outcome before the cycle completes.

#### Scenario: Scheduled collection persists observations
- **WHEN** the scheduler triggers a collection cycle and mapping succeeds
- **THEN** the resulting observations and outcome are written to production storage

#### Scenario: Partial mapping still persists available observations
- **WHEN** a collection cycle produces both observations and failures
- **THEN** available observations and the partial outcome are persisted

### Requirement: Schema migration is safe and testable

New tables MUST be created by an Alembic migration. The migration MUST be tested against a copy of the existing database before applying to the configured database. The existing tables MUST remain unchanged by the migration.

#### Scenario: Migration adds only new tables
- **WHEN** the initial Alembic migration is applied to the existing database
- **THEN** the `observations` and `collection_outcomes` tables exist and all pre-existing tables are unchanged

#### Scenario: Migration is applied in tests via Alembic
- **WHEN** focused tests create a temporary SQLite database
- **THEN** they apply the same Alembic migration, not an independent schema creation
