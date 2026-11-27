# Agent Knowledge Workflow

This workflow is tool-independent. Follow the concise loading hierarchy in [README.md](README.md); do not preload every knowledge file. Follow the STE-inspired writing policy in [MEMORY_POLICY.md](MEMORY_POLICY.md).

## Before task work

1. Read `AGENTS.md` first.
2. Read only the relevant concise root entry point (`README.md`, `CURRENT_STATUS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, or `DATA_SOURCES.md`).
3. If continuing active work, read `HANDOFF.md`.
4. Use [INDEX.md](INDEX.md) and targeted filesystem search to select only relevant topic files.
5. Check relevant code, tests, and decision records. Compare important claims with cited source. Flag stale, conflicting, proposed, or unverified information.

## Context and output

- Use targeted Hindsight `recall` or `reflect` when prior decisions or history matter. Verify results against canonical Markdown and source code.
- Do not reread files already available in context unless you need to verify a detail or inspect a changed version.
- Extract relevant lines or records instead of printing entire files, logs, or datasets.
- Preserve full diagnostic output when debugging requires it. RTK output is condensed; use `rtk bypass <command>` when the condensed result is incomplete or unusable.
- Summarize decisions, constraints, errors, and next actions. Keep handoffs concise.
- Do not repeat details already available in linked documents.
- Use reusable PowerShell command blocks for repeated workflows. Include conditions and expected results.

## During and after work

- State the evidence and scope of material findings. Keep fact, observation, interpretation, research, proposal, decision, and history distinct.
- Capture failed approaches only when they are likely to prevent repeated work. Avoid trivial implementation details and duplicated root documentation.
- Preserve user data and historical observations. Never store secrets or private payloads.
- Update the relevant small topic record and `knowledge/INDEX.md` when needed. Update `HANDOFF.md` after significant work.
- Verify links, evidence, statuses, and actual Git changes before reporting.

## Hindsight (optional)

Skip Hindsight for routine tasks. Use targeted recall when prior context may change the answer, then verify returned paths against current docs/source. Reserve reflect for synthesis across memories when targeted recall and canonical files do not resolve the question; use the low budget by default. If Hindsight differs, canonical evidence wins. Retain only curated durable facts or concise useful outcomes, with path/status/date where possible. Do not ingest whole source trees or sessions automatically. Follow [Hindsight Usage Policy](HINDSIGHT.md).
