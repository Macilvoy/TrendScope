# Tasks

## 1. Domain Contracts

- [x] 1.1 Define database- and ORM-independent observation and collection outcome types; test required identity/context, allowed statuses, UTC-aware timestamps, and timestamp separation.
- [x] 1.2 Test unit representation (`unitless` or canonical unit string), required quality for observed values, optional source reference/raw payload, and all four value states, including actual zero.
- [x] 1.3 Test duplicate rules: identical repeated ID/payload is idempotent, conflicting payload under one ID is rejected without replacement, and distinct IDs remain distinct at equal timestamps.

## 2. Isolated SQLite Test Adapter

- [x] 2.1 Add test-owned SQLAlchemy metadata and a SQLite adapter using only the temporary database fixture; verify UTC instant round trips and ensure production metadata/schema stays unchanged.
- [x] 2.2 Verify SQLite test persistence applies the specified duplicate rules and retains missing, unavailable, invalid, and observed-zero states; run focused contract tests.

## 3. Documentation

- [x] 3.1 Update `knowledge/architecture/data-contract.md` with implemented contract semantics and evidence; label production persistence, provider ID derivation, and metric mappings as deferred.
