# observation-data-contract Specification

## Purpose

Define platform-neutral metric observations and collection outcomes with stable duplicate semantics and explicit value meaning.

## Requirements

### Requirement: Observation identity defines duplicate semantics

Each observation MUST carry a caller-supplied opaque `observation_id`, unique for each distinct observation. Repeated delivery with the same ID and identical validated contract fields, including optional fields, is an idempotent duplicate. Reuse of the ID with any different contract field MUST be rejected without replacing the original. Distinct IDs MUST remain distinct even for the same entity, metric, and timestamp.

#### Scenario: Same observation is delivered twice
- **WHEN** an observation with an existing ID and identical payload is delivered again
- **THEN** the receiver treats it as an idempotent duplicate

#### Scenario: Conflicting payload reuses an ID
- **WHEN** an observation arrives with an existing ID but a different payload
- **THEN** the receiver rejects the conflict and preserves the original observation

#### Scenario: Distinct observations share a timestamp
- **WHEN** observations for the same entity and metric have distinct IDs and equal timestamps
- **THEN** both observations remain distinct and addressable

### Requirement: Observation, collection, and processing times have distinct meanings

`observed_at` MUST mean the source-reported time the metric applied and MAY be absent when the source provides no such time. `processed_at` MUST mean when TrendScope normalized the observation and MUST be present. Collection outcomes MUST record `started_at` and MAY record `completed_at` until collection finishes. Present timestamps MUST be timezone-aware UTC instants; one timestamp MUST NOT substitute for another.

#### Scenario: Source omits observation time
- **WHEN** a source provides a metric value without its observation time
- **THEN** `observed_at` remains absent and `processed_at` records normalization time

#### Scenario: Collection completes
- **WHEN** a collection outcome finishes
- **THEN** its `completed_at` records completion separately from `started_at` and each observation's `processed_at`

### Requirement: Metric units, quality, and provenance are explicit

Each observation MUST identify platform and provider entity ID, canonical metric key, unit, source, collection ID, and processing time. Unit MUST be the canonical metric unit string or `unitless`. For an observed value, quality MUST be explicitly classified as measured, estimated, derived, or AI-generated. Source reference details and raw provider payload MAY be absent.

#### Scenario: Observed unitless metric is represented
- **WHEN** a valid unitless metric value is normalized
- **THEN** the observation carries unit `unitless`, an explicit quality classification, and required source and collection provenance

#### Scenario: Optional source details are unavailable
- **WHEN** an observation has required source provenance but no permitted endpoint detail or raw payload
- **THEN** the observation remains valid without inventing optional source details

### Requirement: Value state distinguishes zero from unavailable data

Each observation MUST carry a value state. `observed` requires a numeric value, including zero. `missing` means the source omitted a value. `unavailable` means the source explicitly reported that the metric could not be provided. `invalid` means the source supplied a value that failed validation. Non-observed states MUST carry no numeric value; invalid input MAY be retained as diagnostic text.

#### Scenario: Actual zero is observed
- **WHEN** a source reports a valid numeric value of zero
- **THEN** the contract retains value zero with state `observed`

#### Scenario: Source omits a metric
- **WHEN** the source response contains no value for a metric
- **THEN** the contract uses state `missing` with no numeric value

#### Scenario: Source reports metric unavailable
- **WHEN** the source explicitly reports that a metric is unavailable
- **THEN** the contract uses state `unavailable` with no numeric value

#### Scenario: Supplied value fails validation
- **WHEN** a source supplies a value that fails validation
- **THEN** the contract uses state `invalid`, stores no numeric value, and may retain diagnostic text

### Requirement: Collection outcomes preserve partial failure

Each collection outcome MUST carry a unique collection ID, platform, source, `started_at`, and status (`running`, `success`, `partial`, or `failed`). `running` MUST have no `completed_at`; each finished status MUST have one. The outcome MUST preserve error details when collection fails or partially succeeds. A partial result MUST NOT be reported as complete success.

#### Scenario: Collection partially succeeds
- **WHEN** a collection returns usable observations and also reports item or request failures
- **THEN** the outcome records partial status and retains failure details alongside successful observations

#### Scenario: Collection timestamps reflect lifecycle
- **WHEN** a collection outcome changes from running to a finished status
- **THEN** it gains `completed_at` while retaining its original `started_at`

### Requirement: Repository enforces data-contract duplicate semantics in production storage

An `ObservationRepository` writing to production storage MUST enforce the duplicate-idempotent and conflict-reject semantics defined by the observation data contract. These semantics MUST be enforced at the storage layer, not only at the in-memory validation layer. A duplicate write MUST succeed as a no-op. A conflicting write MUST be rejected and the original record preserved.

#### Scenario: Duplicate semantics are enforced at the storage layer
- **WHEN** the same observation is delivered to production storage more than once
- **THEN** the storage layer enforces idempotent behavior independently of any in-memory check

#### Scenario: Conflict semantics are enforced at the storage layer
- **WHEN** a conflicting observation is delivered to production storage
- **THEN** the storage layer rejects the write without in-memory pre-checks being required
