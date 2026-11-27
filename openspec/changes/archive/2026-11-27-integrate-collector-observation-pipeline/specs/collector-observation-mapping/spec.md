# Spec Delta

## ADDED Requirements

### Requirement: Production collection uses mapped observations

Scheduled collection and manual refresh MUST map normalized metrics to observations before projecting values into the existing snapshot model. Missing or invalid observation values MUST project as null; observed numeric values MUST retain their value.

#### Scenario: Roblox metrics preserve snapshot values
- **WHEN** a Roblox result contains valid values for `ccu`, `visits`, `favorites`, `likes`, or `dislikes`
- **THEN** the existing snapshot columns retain those values from the mapped observations

#### Scenario: Fortnite recommendations preserve the legacy snapshot field
- **WHEN** a Fortnite result maps `likes` to canonical `recommendations`
- **THEN** the value is written to the existing snapshot `likes` column

#### Scenario: Expected metrics are missing
- **WHEN** a collector expects a metric but returns no numeric value
- **THEN** the mapped observation is `missing` and the corresponding snapshot field remains null

### Requirement: Collection outcomes surface request and item failures

Scheduled runs MUST build a collection outcome from completed items and all surfaced request and item failures. Runs with successes and failures MUST be partial and retain failure details; runs with failures and no successful items MUST be failed.

#### Scenario: A swallowed sub-request fails after usable results
- **WHEN** collection returns usable game data and a Roblox or Fortnite sub-request fails
- **THEN** the outcome is partial and retains the failure detail

#### Scenario: Watched game refresh fails
- **WHEN** a watched-game request raises while other collection items succeed
- **THEN** the outcome is partial and retains an item-scoped failure

#### Scenario: All collection requests fail
- **WHEN** collection records failures and no game item succeeds
- **THEN** the outcome is failed and retains the failure details

### Requirement: Existing snapshot and API contracts remain compatible

Integration MUST keep the existing hourly snapshot bucket, duplicate check, columns, source, and raw payload behavior. API response shapes MUST remain unchanged; scheduled partial runs MUST use status `partial`, while all-failed runs retain legacy status `error`.

#### Scenario: Same-hour snapshot already exists
- **WHEN** another mapped result for a game arrives in the same hourly bucket
- **THEN** the existing snapshot remains unchanged and no duplicate snapshot is created

#### Scenario: Collector status is read through the existing route
- **WHEN** a client requests collector status after a partial run
- **THEN** the response keeps its existing fields and reports status `partial` with failure details in the existing error field

#### Scenario: Manual refresh response is read
- **WHEN** a client refreshes one game
- **THEN** the response keeps its existing success boolean shape
