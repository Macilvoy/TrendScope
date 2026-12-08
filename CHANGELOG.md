# TrendScope Changelog

This log records verified project changes and documentation checkpoints. Git history begins with the initial scaffold commit (2026-11-26); work after that date is recorded below with its commit where applicable. Dates are documentation/inspection dates, not claimed release dates.

## 2026-11-26

### Project inspection baseline recorded

- Inspected the existing M1 application, local Python/Node environments, launch scripts, collector source, and SQLite databases.
- Recorded six SQLite tables with zero rows in the active and `_BACKUP` databases at inspection time. No database writes were made.
- Recorded that the app includes a FastAPI/SQLAlchemy/SQLite backend, React/TypeScript/Vite UI, Roblox and Fortnite collector adapters, and an in-process APScheduler. The native desktop shell and most product modules are not implemented.
- Verification: placeholder pytest test passed under system Python 3.14.2; TypeScript no-emit check passed. No live app, collector, migration, or Vite build was run.

### Initial project documentation prepared

- Added `AGENTS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, and `DATA_SOURCES.md` to describe agent rules, current/target architecture, proposed phases, and source access status.
- Added official documentation references for source capabilities and restrictions where verified; marked endpoint-specific/live behavior requiring further research.
- Preserved existing `README.md` and `CURRENT_STATUS.md` content during that documentation task.

### Handoff checkpoint established and documentation protocol added

- Added `HANDOFF.md` with current implementation state, decisions, prior verification results, unresolved issues, next steps, and Git limitation.
- Extended `AGENTS.md` with the required handoff cadence and checkpoint fields.
- Updated `CURRENT_STATUS.md` to include the root documentation set and distinguish source-document review from live API verification.
- No application code or database content changed; no dependencies were installed.

## 2026-11-27

### Canonical Markdown system reorganized

- Rewrote root overview files to keep status, architecture, roadmap, and provider entry points concise.
- Split detailed current implementation, proposed architecture/data contract, current data/history behavior, collection flow, adapter behavior, local operations, provider research, and dated checkpoints into topic-specific knowledge files.
- Preserved the previous detailed roadmap, project inspection, M1.5 checkpoint, and Hindsight setup note as dated proposal/history records.
- Resolved the sample-chart status contradiction by verifying `frontend/src/App.tsx`: it renders an empty historical-data state. `ARCHITECTURE.md` and current implementation notes now reflect source; the 2026-11-26 handoff is retained as history.
- Updated agent loading instructions to use the relevant concise entry points and task-specific documents rather than preloading the full knowledge base.
- No application source, database, or Hindsight configuration/memories were modified.
### M2 data contract, collection pipeline, and game search

- Strengthened data contracts and game search (commit `4709727`).
- Delivered the M2 data contract, collector-observation pipeline, and search-by-external-id support (commit `ec6687e`). Tracked as archived OpenSpec changes `define-data-contract-test-baseline`, `map-collector-results-to-observations`, `integrate-collector-observation-pipeline`, and `search-games-by-external-id`.
- Limited routine Hindsight use in agent documentation (commit `59e5578`).

## 2026-12-08

### Observation persistence via Alembic (commit `0e54622`)

- Added `ObservationRepository` and wired it into `CollectionService`: observations and collection outcomes now persist after each mapping cycle.
- Added an Alembic migration environment at `backend/migrations/` with initial revision `20261128_01` creating `observations` and `collection_outcomes`.
- Migrated the configured SQLite database after inspecting schema/data and verifying a restorable backup (`data/database/trendscope.db.pre-alembic.bak`). 7 observations and 7 collection outcomes stored.
- Backend suite passed 86/86. Tracked and archived as `2026-12-08-persist-observations-alembic`; main specs synced (`observation-persistence` created, `observation-data-contract` amended, `games-library-search` format defect fixed).

### Local LLM benchmark harness (commit `669349e`)

- Added `benchmarks/local_llm/`: benchmark runners, scorers, task definitions for six categories (agent, coding, memory, reasoning, structured output, TrendScope), v2 toolchain with rescore scripts, and a results dashboard. Generated results, responses, and dashboard output are gitignored.
- Marked finished 2026-12-08 and tracked retroactively as archived change `2026-12-08-local-llm-benchmark`.

### Tracking reconciliation

- Updated `ROADMAP.md` (planning boundary now reflects completed M2 data work; benchmark listed as finished tooling), `CURRENT_STATUS.md`, `HANDOFF.md`, and `knowledge/INDEX.md` to match implementation state.
