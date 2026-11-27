# collector-observation-mapping Specification

## Purpose

Define a platform-aware mapping from normalized collector results to observation records and collection outcomes without requiring production persistence.

## Requirements

### Requirement: Normalize recognized metrics with platform-specific meaning

The mapping MUST translate recognized Roblox and Fortnite metric keys into canonical metric keys and units. It MUST preserve platform differences and MUST NOT treat differently named provider metrics as equivalent without an explicit mapping.

#### Scenario: Fortnite recommendations retain their meaning
- **WHEN** a Fortnite result contains the normalized `likes` key from recommendations
- **THEN** the observation uses canonical metric key `recommendations` and a count unit

#### Scenario: Roblox likes retain their meaning
- **WHEN** a Roblox result contains the `likes` key
- **THEN** the observation uses canonical metric key `likes` and a count unit

#### Scenario: Fortnite aggregate metrics retain their units
- **WHEN** a Fortnite result contains `minutes_played` or `minutes_per_player`
- **THEN** each observation uses its matching canonical key and a minutes-based unit

### Requirement: Map expected metric values without losing value state

For each recognized expected metric, the mapping MUST preserve numeric zero as observed, represent omitted or null values as missing, and represent supplied non-numeric values as invalid with diagnostic text. It MUST NOT infer unavailable state without an explicit provider signal.

#### Scenario: Expected metric is omitted
- **WHEN** a recognized metric is expected for a result but absent or null
- **THEN** the mapping emits an observation with state `missing` and no numeric value

#### Scenario: Metric value is zero
- **WHEN** a recognized metric contains numeric zero
- **THEN** the mapping emits an observed value of zero

#### Scenario: Metric value is invalid
- **WHEN** a recognized metric contains a non-numeric value
- **THEN** the mapping emits state `invalid` with no numeric value and diagnostic text

### Requirement: Generate stable observation identity and preserve provenance

Each mapped observation MUST have a deterministic ID for the same collection, platform, provider entity, and canonical metric. It MUST carry provider entity ID, metric unit, source, collection ID, and processing time; source observation time MUST remain absent when the provider result supplies none.

#### Scenario: Mapping is repeated for the same collection
- **WHEN** identical normalized input and collection context are mapped again
- **THEN** corresponding observations have the same IDs and contract fields

#### Scenario: A later collection observes the same metric
- **WHEN** the same entity and metric are mapped under a different collection ID
- **THEN** the observation ID differs

#### Scenario: Provider result has no observation timestamp
- **WHEN** a normalized result contains no source-reported metric timestamp
- **THEN** `observed_at` is absent and `processed_at` records the supplied processing time

### Requirement: Build collection outcomes from explicit failures

Collection outcomes MUST preserve supplied request- and item-scoped failures. A collection with successful items and failures MUST be partial; a collection with failures and no successful items MUST be failed; a collection with no failures MUST be successful.

#### Scenario: Some items succeed and some fail
- **WHEN** a collection has at least one successful item and one or more request or item failures
- **THEN** its outcome is partial and retains each supplied failure scope and detail

#### Scenario: No items succeed
- **WHEN** a collection has failures and no successful items
- **THEN** its outcome is failed and retains the failure details

#### Scenario: Collection has no failures
- **WHEN** a collection completes without request or item failures
- **THEN** its outcome is successful
