# TrendScope Changelog

This log records verified project changes and documentation checkpoints. Available Git history contains only the initial scaffold commit, so it cannot reconstruct implementation changes made afterward. Dates below are documentation/inspection dates, not claimed release dates for the M1 code.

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

## Unreleased

- No additional released changes are recorded here. The M1.5 implementation checkpoint is preserved in [the dated session record](knowledge/sessions/2026-11-26-m15-checkpoint.md); the current uncommitted work is summarized in `HANDOFF.md`.

## 2026-11-27

### Canonical Markdown system reorganized

- Rewrote root overview files to keep status, architecture, roadmap, and provider entry points concise.
- Split detailed current implementation, proposed architecture/data contract, current data/history behavior, collection flow, adapter behavior, local operations, provider research, and dated checkpoints into topic-specific knowledge files.
- Preserved the previous detailed roadmap, project inspection, M1.5 checkpoint, and Hindsight setup note as dated proposal/history records.
- Resolved the sample-chart status contradiction by verifying `frontend/src/App.tsx`: it renders an empty historical-data state. `ARCHITECTURE.md` and current implementation notes now reflect source; the 2026-11-26 handoff is retained as history.
- Updated agent loading instructions to use the relevant concise entry points and task-specific documents rather than preloading the full knowledge base.
- No application source, database, or Hindsight configuration/memories were modified.
