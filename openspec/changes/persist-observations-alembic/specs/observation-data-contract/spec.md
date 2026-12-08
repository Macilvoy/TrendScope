# observation-data-contract Specification (delta)

## ADDED Requirements

### Requirement: Repository enforces data-contract duplicate semantics in production storage

An `ObservationRepository` writing to production storage MUST enforce the duplicate-idempotent and conflict-reject semantics defined by the observation data contract. These semantics MUST be enforced at the storage layer, not only at the in-memory validation layer. A duplicate write MUST succeed as a no-op. A conflicting write MUST be rejected and the original record preserved.

#### Scenario: Duplicate semantics are enforced at the storage layer
- **WHEN** the same observation is delivered to production storage more than once
- **THEN** the storage layer enforces idempotent behavior independently of any in-memory check

#### Scenario: Conflict semantics are enforced at the storage layer
- **WHEN** a conflicting observation is delivered to production storage
- **THEN** the storage layer rejects the write without in-memory pre-checks being required
