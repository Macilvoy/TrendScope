---
id: TS-RESEARCH-20261126-roadmap-proposal
title: Product roadmap proposal (2026-11-26)
type: prospective
status: proposal
created_at: 2026-11-26
updated_at: 2026-11-27
source:
  - ../../ROADMAP.md (pre-reorganization proposal)
  - ../../HANDOFF.md
evidence:
  - "The original roadmap marked all phases as planned and listed objectives, dependencies, and completion criteria."
confidence: high
scope: project
related:
  - ../../ROADMAP.md
  - ../architecture/target-architecture.md
  - ../architecture/data-contract.md
supersedes: []
---

## Proposal

This record preserves the detailed objectives and acceptance criteria from the original `ROADMAP.md`. It is planning material, not an approved implementation decision. Root `ROADMAP.md` is the concise navigation/status entry point.

## Proposed phases and completion criteria

### 1. Foundation and reliability

**Objective:** Make local startup, configuration, health, UI states, and test execution reliable; separate app creation from scheduler side effects; document supported setup.

**Dependency:** Existing M1 prototype.

**Completion criteria:** Python 3.13 backend tests run in the project environment; API tests use temporary storage; scheduler can be disabled in tests; health reflects actual configuration; frontend renders real empty/loading/error states; setup and shutdown are repeatable; automated smoke coverage is green.

### 2. Data collection and historical storage

**Objective:** Define normalized entities/metrics and provenance; add PostgreSQL, SQLAlchemy models, Alembic migrations, safe SQLite import path, collector reliability, and DuckDB/Parquet derived history.

**Dependencies:** Phase 1; official provider policy review; verified backup and restore procedure before migration.

**Completion criteria:** Migrations tested against a copied database; source SQLite remains recoverable; normalized records include UTC observation time, units, quality, source and freshness; repeated collection preserves distinct observations; adapters have fixture and failure-path tests; throttling/retries/outcomes are observable; DuckDB/Parquet can be rebuilt from primary records.

### 3. Market intelligence and timeline

**Objective:** Deliver platform rankings, metric timelines, growth calculations, comparisons, and explainable breakout detection.

**Dependencies:** Phase 2 coverage, normalized metrics, and sufficient historical observations.

**Completion criteria:** API and UI return rankings/timelines from stored observations; every chart indicates provider, time window, freshness, and coverage; formulas are versioned and tested on deterministic fixtures; empty/insufficient-history cases never fabricate values.

### 4. Topics and cross-platform intelligence

**Objective:** Classify genres, subgenres, themes, and mechanics; connect comparable Roblox experiences and Fortnite islands; identify shared or platform-specific trends.

**Dependencies:** Phases 2 and 3; labeled taxonomy and cross-platform mapping data.

**Completion criteria:** Taxonomy is versioned; classifications include source/method and confidence; mapping tests cover ambiguous cases; cross-platform trends only appear with traceable supporting records and coverage indicators.

### 5. Reports and alerts

**Objective:** Create reusable comparisons/reports and configurable local alerts for trends, growth, and watched games.

**Dependencies:** Phases 2 and 3; phase 4 for topic-based reports.

**Completion criteria:** Reports can be generated from reproducible query parameters and include source/time-window metadata; alert rules and delivery state persist; duplicate alerts are controlled; rule evaluation and report output have automated tests.

### 6. Discovery and SEO

**Objective:** Analyze public game/island titles, descriptions, categories, discoverability signals, and keyword/topic coverage.

**Dependencies:** Phases 2 and 4; verified public metadata sources and platform policies.

**Completion criteria:** Recommendations cite observed fields and method; no ranking guarantee is implied; fields are freshness-aware; fixtures test normalization and suggestions; unsupported signals are explicitly unavailable.

### 7. Social intelligence

**Objective:** Add compliant research integrations for YouTube and Reddit, Google Trends where API access is available, and TikTok only where legitimate account eligibility permits.

**Dependencies:** Phase 2 provenance/retention controls; official access and policy review per provider.

**Completion criteria:** Each adapter uses approved access, credentials, quotas, and retention rules; deleted/revoked data handling is tested; social signals are distinguished from platform gameplay metrics; integration can be disabled independently.

### 8. Development Lab

**Objective:** Support game concept generation, market gap analysis, validation plans, and iteration tracking using deterministic evidence and optional cloud AI.

**Dependencies:** Phases 3 and 4; AI provider interface and provenance.

**Completion criteria:** Idea outputs link to evidence and separate measured facts from derived suggestions; AI is optional; generation inputs/outputs and model metadata are auditable; validation workflows have persistence and tests.

### 9. Private creator analytics

**Objective:** Import or retrieve private analytics for games the user owns or is authorized to access.

**Dependencies:** Phase 2 secure credential design; official platform integrations and user authorization.

**Completion criteria:** Access requires explicit authorization and minimum scopes; tokens are stored securely; revoke/disconnect removes credentials; imported private metrics have separate access control and provenance; permission and revocation paths are tested.

### 10. Studio collaboration

**Objective:** Add studio workspaces, roles, shared reports/watchlists, and collaborative workflows.

**Dependencies:** Stable data model, identity/security design, and authorization model across phases 1–9.

**Completion criteria:** Workspace boundaries and roles are enforced by API tests; audit events cover access changes; shared objects have explicit ownership; backup/export and account removal behaviors are documented and tested.

## Original immediate-next-step list

These were proposals recorded with the original roadmap, not claims of completed work:

1. Harden the M1 foundation and tests; remove misleading demo/status behavior.
2. Specify normalized identity, metric, provenance, quality, and immutable history contracts.
3. Design migration and verified backup/restore using a database copy; preserve existing SQLite files.
4. Verify official Roblox and Fortnite API schemas and restrictions; record exact sources and review dates in `DATA_SOURCES.md`.
5. Build M2 migrations and collector tests before enabling new collection by default.
