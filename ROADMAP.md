# Roadmap

**Status:** proposal and planning reference. Only work verified in source and the dated handoff should be called implemented. No detailed M2 schema or migration design is approved by this file.

## Current milestone

The 2026-11-26 handoff reports an M1.5 reliability baseline: app-factory isolation, temporary-SQLite API tests, more accurate health/configuration reporting, and removal of synthetic dashboard trend values. This is a dated checkpoint, not a fresh verification. See [CURRENT_STATUS.md](CURRENT_STATUS.md) and [the historical checkpoint](knowledge/sessions/2026-11-26-m15-checkpoint.md).

## Proposed sequence

1. **M2 — Data infrastructure:** define identity, metric, provenance, quality, freshness, and immutable-history contracts; add migration safety; formalize collectors; move primary records to PostgreSQL only after validation; use DuckDB/Parquet as rebuildable derived data.
2. **M3 — Market intelligence:** rankings, timelines, growth, comparisons, and explainable breakout signals from sufficient stored observations.
3. **M4 — Topics and cross-platform intelligence:** versioned taxonomy and traceable mappings.
4. **M5 — Reports and alerts:** reproducible reports and persistent local alert rules.
5. **M6 — Discovery and SEO:** evidence-linked discovery signals and suggestions.
6. **M7 — Social intelligence:** compliant, independently gated provider integrations.
7. **M8 — Development Lab:** evidence-linked planning and iteration support with optional AI.
8. **M9 — Private creator analytics:** authorized access/import with minimum scopes and revocation.
9. **M10 — Studio collaboration:** workspaces, roles, and shared workflows after identity/security design.

The detailed objectives, dependencies, acceptance criteria, and original sequencing are preserved as a **proposed plan** in [the roadmap proposal record](knowledge/research/product-roadmap-proposal.md). M2 task details are also linked from [target architecture](knowledge/architecture/target-architecture.md) and [data contract](knowledge/architecture/data-contract.md).

## Immediate planning boundary

M2 data infrastructure has landed: the database-independent data contract, collector-observation pipeline, and Alembic-managed persistence are implemented and archived (see [CURRENT_STATUS.md](CURRENT_STATUS.md)). The configured SQLite database was migrated to revision `20261128_01` after a verified restorable backup. Propose the next M2 step (for example, market-intelligence queries over stored observations) as a new OpenSpec change before implementation. Migration safety rules still apply to any future schema change: inspect schema and data, verify a restorable backup, and test on a copy. See [data and history](knowledge/architecture/data-model-and-history.md) and [AGENTS.md](AGENTS.md).

## Completed development tooling

- **Local LLM benchmark harness (finished 2026-12-08):** `benchmarks/local_llm/` provides runners, scorers, task definitions for six categories, and a results dashboard for evaluating local model candidates. Tracked retroactively as [archived change 2026-12-08-local-llm-benchmark](openspec/changes/archive/2026-12-08-local-llm-benchmark/proposal.md). This is development tooling, not a product milestone.
