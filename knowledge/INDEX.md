# Knowledge Index

Use this index to load only the topic needed for the current task. Root overview files and source remain authoritative; this index is navigation, not a second project specification.

## Task entry points

| Task | Start with |
|---|---|
| Current code, UI, API, implemented features | [Current implementation](architecture/current-implementation.md), then inspect cited source |
| Database schema, snapshots, history | [Data model and history](architecture/data-model-and-history.md); [implemented observation contract and deferred storage design](architecture/data-contract.md) |
| System boundaries or future architecture | [Architecture overview](../ARCHITECTURE.md), then [target architecture proposal](architecture/target-architecture.md) |
| Provider adapters and collection flow | [Platform adapters](architecture/platform-adapters.md) and [collection pipeline](architecture/collection-pipeline.md) |
| Local startup, scheduler, or service security | [Local operations](architecture/local-operations.md), then [README](../README.md) |
| Provider terms/capabilities or candidate sources | [Data Sources overview](../DATA_SOURCES.md), then dated [provider access research](research/provider-access.md) |
| Project work sequencing | [Roadmap](../ROADMAP.md); detailed acceptance criteria are in the [dated proposal record](research/product-roadmap-proposal.md) |
| Continue in-progress work | [Current handoff](../HANDOFF.md) |
| Codex context and tool-output workflow | [Agent knowledge workflow](AGENT_INTEGRATION.md) |
| Approved decision or decision proposal | [Decision records](decisions/README.md) and [decision template](templates/decision.md) |
| Hindsight use and authority boundary | [Hindsight usage policy](HINDSIGHT.md) |

## On-demand evidence and history

- [Documentation inventory](DOCUMENTATION_INVENTORY.md) — dated audit of file purpose, authority, status, overlap, and disposition.
- [2026-11-26 project inspection](observations/2026-11-26-project-inspection.md) — dated DB counts, environment, and early verification; not current status.
- [2026-11-26 M1.5 checkpoint](sessions/2026-11-26-m15-checkpoint.md) — dated work/results now superseded by the current handoff.
- [2026-11-26 Hindsight setup note](sessions/2026-11-26-hindsight-setup.md) — historical install/readiness details; not runtime status.
- [Research folder](research/README.md), [observations](observations/README.md), [experiments](experiments/README.md), [incidents](incidents/README.md), [open questions](open-questions/README.md), [sessions](sessions/README.md), and [principles](principles/README.md) describe how to add future records; none implies an approved decision unless a record explicitly says so.

## Approval status

There are **no standalone approved architecture decisions** at this index date. The target architecture and roadmap are proposals; project-wide engineering constraints in `AGENTS.md` are governing instructions, not evidence that their target behavior is implemented.
