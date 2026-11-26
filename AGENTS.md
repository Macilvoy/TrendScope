# TrendScope Agent Instructions

## Product and platform scope

TrendScope is a local Windows market intelligence and development suite for professional Roblox and Fortnite studios. Treat both platforms as first-class and equally supported. The long-term product includes market rankings and trends, competitor analytics, topics and mechanics, cross-platform insights, discovery/SEO, social research, reports/alerts, development planning, authorized creator analytics, and studio collaboration. Do not describe planned modules as implemented.

## Stack and architecture

Target stack: Python 3.13, FastAPI, Pydantic, SQLAlchemy and Alembic; React + TypeScript + Tailwind; PostgreSQL for primary records; DuckDB + Parquet for analytical/historical workloads; APScheduler initially; pytest and Playwright; pywebview for the Windows desktop shell. Use deterministic local analytics by default. Cloud AI providers are optional adapters; local LLM inference is not a requirement.

Keep platform-independent records and metric definitions separate from provider adapters. Each provider collector must implement a documented interface, preserve source attribution, and report freshness, units, quality, and collection errors. Keep API boundaries explicit: UI calls the local FastAPI service; provider credentials and external requests stay in backend adapters; analytical files are derived data with a rebuild path.

## Engineering conventions and quality

- Inspect the relevant code, tests, data model, and documentation before editing. Follow existing formatting unless a focused change improves consistency.
- Prefer small typed modules, explicit Pydantic schemas, dependency-injected services, and clear error handling. Keep routes thin; keep provider-specific parsing inside its adapter.
- Add tests for behavior and regression risks. Use temporary databases and mocked HTTP responses; tests must not call live providers or touch a user's real database.
- Test the affected backend, frontend, migrations, or end-to-end flows after implementation. Report exact commands and results; distinguish checks that were not run.
- Keep docs aligned with the code and record unverified assumptions explicitly.

## Data, migrations, and preservation

- Never reset, delete, rewrite, or silently migrate user data. Never overwrite historical observations. Historical snapshots are append-only; corrections should be represented as new observations or explicit versioned correction records.
- Before any schema migration, inspect the current schema and data, create and verify a restorable backup, and test the migration against a copy. Preserve original database files until the migrated result is validated.
- Use Alembic for schema changes. Make migrations reversible where practical; document any irreversible transformation and obtain explicit approval first.
- Distinguish observation time from processing time, deduplication identity, and freshness. Store UTC timestamps, metric units/definitions, provider/source identifiers, and raw provenance where policy permits.

## Integrations and provenance

- Verify API capabilities, terms, authentication, rate limits, retention, and permitted uses against current official provider documentation before implementing or claiming them. Link the official source and date the verification.
- Build independent adapters with pagination, bounded concurrency, timeouts, retry/backoff for transient errors, rate-limit handling, and structured per-request outcomes. Never disguise a failed or partial collection as success.
- Record where each value came from and when it was observed. Label values as measured, estimated, derived, or AI-generated. Preserve a reproducible derivation for computed metrics.
- Do not scrape private surfaces, bypass access controls, or collect private creator analytics without explicit authorization and supported access.

## Truthfulness and AI

Never fabricate records, metrics, trends, API fields, or provider capabilities. Missing data stays missing, not zero. Do not present estimates, projections, synthetic/demo values, or AI output as measured facts. Label confidence and methodology where applicable. AI providers must be pluggable, optional, and auditable; keep deterministic analytics usable without AI credentials.

## Security and credentials

- Never commit secrets, tokens, cookies, personal data, or populated environment files. Use ignored local environment files or a suitable OS credential store; provide safe examples with placeholders.
- Keep the local service bound to loopback by default. Validate inputs, restrict CORS, avoid logging credentials or sensitive raw payloads, and do not expose a development server to a network without an explicit security design.
- Request only the minimum scopes needed for authorized creator integrations. Explain the data accessed and provide revocation/deletion paths.

## Workflow and authorization

1. Inspect before editing and state relevant assumptions.
2. Implement incrementally with focused, reviewable changes.
3. Add or update tests and run the relevant checks.
4. Review the diff and ensure no unrelated files or user data changed.
5. Report files changed, behavior, test results, and remaining risks.

Never make destructive changes, delete historical data, overwrite user files, or change external accounts without explicit user approval. Ask before irreversible operations; routine local code and documentation changes within the task scope are authorized.

## AI agent handoff protocol

Maintain the root `HANDOFF.md` as the authoritative current checkpoint. Update it after every significant task, before stopping a session, when work is interrupted or blocked, and whenever the user requests a handoff. Keep the current state concise; retain important decisions without appending an unbounded activity log.

Every checkpoint must include:

- Current project state and active objective.
- Work completed and files created, modified, or deleted.
- Important implementation decisions and their reasoning.
- Tests/commands executed and actual results (or why they were not run).
- Known bugs, errors, unresolved questions, and incomplete operations/processes.
- Exact next steps in execution order.
- Git branch and working-tree status; if unavailable, state why.

Never include credentials or secrets. Distinguish verified facts from assumptions, do not claim completion without evidence, and disclose uncommitted changes. Before ending a task, verify that `HANDOFF.md` matches the actual project state.
