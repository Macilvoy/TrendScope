# Proposal

## Why

The local LLM benchmark harness was built and used before any OpenSpec tracking existed. It measures local model candidates against TrendScope-relevant workloads, but without a tracked change the workstream was invisible to the planning workflow. This change retroactively records the completed work and closes the tracking gap.

## What Changes

- Record the delivered benchmark harness under `benchmarks/local_llm/`: v1 runner and scorer, task definitions for six categories (agent, coding, memory, reasoning, structured output, TrendScope), and shared config.
- Record the v2 toolchain: extended runner, historical/imported rescore scripts, Codex app-server probes, Antigravity metadata extraction, dashboard builder and server, and manual benchmark prompt export/import.
- Record the ignore rules for generated benchmark data (results, responses, dashboard HTML output, backups) added in commit `669349e`.
- Mark the workstream finished. No further benchmark scope is planned under this change.

## Capabilities

### New Capabilities

None. This is development tooling; it defines no product capability and adds no spec delta.

## Impact

- **Tooling only:** `benchmarks/local_llm/` and `.gitignore`. No application code, schema, or provider configuration changed.
- **Tracking:** resolves the open HANDOFF decision on how to track the benchmark workstream.