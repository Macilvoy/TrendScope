# TrendScope Agent Instructions

## Authority and loading order

- Canonical project Markdown and source code are authoritative. Hindsight is an optional, supplementary retrieval and synthesis layer; verify recalled claims against current files and cited evidence.
- Read this file first. Then read only the concise root entry point relevant to the task: `README.md` for product/use, `CURRENT_STATUS.md` for implementation state, `ARCHITECTURE.md` for system boundaries, `ROADMAP.md` for proposals, or `DATA_SOURCES.md` for provider status.
- Read `HANDOFF.md` when continuing active work. Load only relevant topic documents via `knowledge/INDEX.md` and active OpenSpec specs for the task. Do not read the entire knowledge base or explore unrelated completed or archived OpenSpec changes.
- Load detailed research, dated observations, session history, decisions, and archived material only when needed. See `knowledge/README.md` for the hierarchy and `knowledge/MEMORY_POLICY.md` for record rules.
- Use targeted Hindsight `recall` or `reflect` when prior decisions or history matter. Verify returned claims against canonical Markdown and source code.
- Batch related file reads and searches in parallel. Avoid unnecessary sequential reads and do not reread unchanged files already in context.
- Root entry points summarize and link to canonical detail; do not copy topic documents into them.

## Writing and context efficiency

- Use the STE-inspired writing policy in `knowledge/MEMORY_POLICY.md`. This policy does not claim ASD-STE100 compliance.
- Use short, direct sentences, active voice, one instruction per sentence, and one topic per paragraph.
- Use consistent terms. Remove redundant words and explanations. State conditions and expected outcomes explicitly.
- Prefer precise technical terms. Preserve technical detail and nuance when simplification would reduce accuracy.
- Apply this policy to agent instructions, implementation plans, task descriptions, handoffs, technical summaries, Hindsight entries, and research summaries.
- Do not force simplified language into source code, API specifications, external quotations, or complex technical explanations where precision needs more detail.
- Avoid repeating information already available in linked documents. Keep handoffs concise and record decisions, constraints, errors, and next actions.
- Use targeted line-range reads and targeted extraction instead of repeatedly loading full files, logs, or datasets. Preserve full diagnostic output when debugging needs it. Use RTK's `rtk bypass <command>` when its condensed output is incomplete or unusable.
- Prefer reusable PowerShell command blocks for repeated local workflows. Keep commands scoped and preserve their exit codes and error details.

## Concise Reporting

- Lead with results. Report meaningful changes, decisions, verification, blockers, and required user actions.
- Omit routine commands, inspected files, completed checks, unchanged components, repeated context, and obvious actions unless relevant.
- Keep routine reports to 3–5 short bullets. For substantial tasks, summarize first and include only important details.
- Never hide failures or claim unverified success. Do not invent next steps. Ask only necessary questions.
- Default format: **Result** (accomplishment), **Changes** (important files or behavior), **Verification** (relevant pass/fail results), and **Next** only when user action is required.

## Project scope and technical constraints

- TrendScope is a local Windows market intelligence and development suite for Roblox and Fortnite studios. Treat both platforms as first-class. Product areas listed in the roadmap are not implemented unless verified in source.
- Current code uses FastAPI, React/TypeScript/Vite, SQLAlchemy, SQLite, Roblox/Fortnite collectors, and in-process APScheduler. PostgreSQL, DuckDB/Parquet, Alembic migrations, analytics engines, AI providers, and a native desktop shell are planned, not current architecture. Check `CURRENT_STATUS.md` and `knowledge/architecture/` for details.
- Keep platform-independent records and metric definitions separate from provider adapters. Keep external requests and credentials in backend adapters. Deterministic local analytics are the default; AI is optional and auditable.
- Never fabricate values or provider capabilities. Missing data stays missing. Distinguish measured, estimated, derived, and AI-generated information and retain provenance.
- Keep the local service bound to loopback by default. Do not bypass access controls or collect private creator analytics without authorized, supported access.

## Data and integration safety

- Never reset, delete, rewrite, or silently migrate user data. Historical observations are intended to be append-only; current code may not enforce this policy. Corrections must be explicit and versioned.
- Before any schema migration, inspect current schema and data, create and verify a restorable backup, test against a copy, and preserve original files until validation is complete. Use Alembic for schema changes; document irreversible transformations and obtain explicit approval first.
- Keep observation time, processing time, deduplication identity, units, freshness, source/provider, and provenance distinct where the data contract permits.
- Verify current official provider docs, terms, auth, limits, retention, and permitted use before implementing or claiming integrations. Report partial or failed collections honestly.
- Never commit credentials, tokens, cookies, private data, populated environment files, or secrets.

## Engineering workflow

1. Inspect relevant source, tests, data model, docs, and working-tree changes before editing.
2. Execute straightforward tasks autonomously; skip redundant planning and progress updates. Make focused, reviewable code or documentation changes. Do not overwrite unrelated user changes.
3. Before Python commands, tests, or scripts, identify and use the documented project environment or dependency manager. Follow documented setup; do not use system Python when a project environment exists.
4. If the intended environment is unclear or unavailable, investigate and report before installing or changing dependencies.
5. Add/update tests for behavior and regression risk; use temporary databases and mocked HTTP, never live providers or a user's real database.
6. Derive verification steps from approved OpenSpec acceptance criteria when present. Verify changes with focused tests and one final validation pass, then check affected behavior; keep checks proportional to the change.
7. Inspect the final Git diff for unintended changes. Report what passed, failed, or could not be tested; never claim untested behavior is verified.
8. Fix verification failures when reasonably possible, within the two-attempt limit below. Stop and report blockers when attempts fail or further work cannot make measurable progress.
9. Preserve user data. Do not make unapproved architectural decisions or external account changes.

## Git Safety

- Check `git status` before substantial changes and preserve all pre-existing uncommitted work.
- Never overwrite, discard, reset, or clean unrelated work. Investigate unexpected changes before proceeding.
- Review the final diff after implementation. Never commit, push, rebase, amend, or run destructive Git commands without explicit user approval.
- Use commits as recovery checkpoints when the user approves them. Before rollback, explain the proposed recovery and preserve unrelated work.

## OpenSpec planning workflow

- New features, substantial enhancements, architectural changes, and multi-step refactoring must use OpenSpec. For uncertain requests, investigate first, then decide whether a formal proposal is warranted.
- Discover and invoke the appropriate OpenSpec skill automatically. Do not require the user to name a skill. Small fixes, simple questions, explanations, and trivial documentation changes may bypass OpenSpec.
- Complete planning before substantial implementation. Present the proposal, design decisions, task breakdown, and acceptance criteria for user approval. Do not begin substantial implementation until the user explicitly approves the plan.
- After approval, use the OpenSpec apply workflow and update task progress. Derive checks from approved acceptance criteria and verify affected behavior before completion; report untested criteria without claiming success.
- Keep `ROADMAP.md`, `HANDOFF.md`, and the Markdown knowledge system consistent with the change. Do not duplicate OpenSpec artifacts in those files.

## Anti-loop execution guardrails

- Check whether a component, file, service, or configuration is already present before installing or changing it. Reuse valid existing setup.
- Plan installation, configuration, migration, and troubleshooting before execution. Use a small number of targeted diagnostic commands.
- Allow at most two attempts for one failing operation. Retry only when new evidence supports a specific corrective change and the retry tests a different hypothesis.
- After each attempt, inspect the result. Capture the exact error and identify the failing component and stage.
- Before retrying, inspect relevant logs and configuration. State the likely failure class and why the next action can succeed.
- Change only the component implicated by evidence. Do not restart completed setup or repeat a command that produced the same error without new evidence.
- Stop after two failures, two consecutive actions without measurable progress, repeated configuration changes without validation, or repeated work already completed.
- Stop when the next action has uncertain value or depends on user input. Report progress and ask whether to continue if work becomes unexpectedly expensive or lengthy.
- Require explicit approval before deleting data, resetting a database, removing a working installation, clearing caches that need large downloads, reinstalling a working component, or overwriting global configuration.
- When stopping after failure, report what was attempted, what succeeded, the exact failure, changes made, what stayed unchanged, the likely cause, and the single best next action.
- Never claim success without verification. Preserve full diagnostic output when debugging needs it.

## Documentation and memory maintenance

- `README.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `CURRENT_STATUS.md`, `HANDOFF.md`, and `DATA_SOURCES.md` have distinct roles; their ownership and the detailed topic map are in `knowledge/INDEX.md`.
- Every technical knowledge document must label information as **Verified fact**, **Decision**, **Proposal**, **Observation**, **Research**, or **Historical** as appropriate, with evidence and links. Never promote proposals to decisions without explicit user approval.
- Keep one clear topic per knowledge file. Update links and `knowledge/INDEX.md` when files move or are materially changed. Preserve dated history; do not silently discard it.
- Update `HANDOFF.md` at meaningful milestones in substantial multi-session work and before ending that work. Skip simple questions and trivial changes.
- Keep it concise and actionable. Record the current objective, completed work, remaining tasks, blockers, exact next action, important decisions, verification status, and relevant Git state.
- Link relevant OpenSpec changes instead of copying their specifications or task lists. Remove outdated checkpoint details when updating; describe verified project state, not assumptions.
- Treat `HANDOFF.md` as the current continuation checkpoint, not a history archive. Never include secrets.
- Hindsight may be used for targeted recall/reflect only when available. Do not treat its memories as canonical, auto-ingest whole sessions, or retain new memories unless requested/authorized.
