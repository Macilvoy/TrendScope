# Documentation Inventory (2026-11-27)

This is a snapshot of the Markdown audit performed on 2026-11-27. It records the source files found and the action taken during reorganization. It is navigation/audit metadata, not an authority for technical claims. Update it when the documentation system is reorganized again. The filesystem scan found one repository agent instruction file (`AGENTS.md`); it references the user-level `C:\Users\Macilvoy\.codex\RTK.md`, which was also read.

## Root-level Markdown

| File | Purpose and authority | Information/status | Duplication or conflict found | Action |
|---|---|---|---|---|
| `AGENTS.md` | Agent rules; authoritative project workflow and safety instructions. | Durable policy and implementation constraints. | Duplicated specifics from several root docs; loaded too much knowledge on every significant task. | Condensed; added authority and task-specific loading hierarchy. |
| `README.md` | User/project entry point; authoritative local setup summary. | Current usage with some M1 implementation notes. | Duplicated endpoint, collector, DB, roadmap details; said snapshots were append-only despite code allowing cascading deletion and hour-bucket drops. | Rewritten as concise overview and links. |
| `ARCHITECTURE.md` | High-level architecture summary; authoritative current/target boundary. | Mixed verified current and planned target. | Duplicated `CURRENT_STATUS.md`; said chart had sample values, conflicting with M1.5 handoff and `frontend/src/App.tsx`. | Rewritten concise; detailed current/target topics split under `knowledge/architecture/`; chart claim fixed against source. |
| `ROADMAP.md` | Current sequence/status entry point for future work. | Proposed milestones. | Long acceptance criteria duplicated status and architecture; early wording could imply no milestone work had completed. | Rewritten concise; full proposal preserved in `knowledge/research/product-roadmap-proposal.md`. |
| `CURRENT_STATUS.md` | Current implementation status; authoritative only for the dated inspection basis it states. | Current code inspection mixed with dated DB/environment/test snapshots. | Repeated architecture and handoff details; historical zero-row DB counts and test results could be mistaken as current. | Rewritten with 2026-11-27 source scope; dated facts moved to observations/session record. |
| `HANDOFF.md` | Current continuation checkpoint; authoritative for active work state. | Dated M1.5 checkpoint and next steps. | Its chart state was later than stale architecture text; its “no Hindsight configured” statement was time-bound and unsuitable as current runtime status. | Previous checkpoint preserved in a session record; root file replaced with current documentation-task checkpoint. |
| `DATA_SOURCES.md` | Provider-status entry point; authoritative concise source/integration summary. | Current adapter status plus dated official-source claims. | Large provider catalog duplicated adapter docs and overwhelmed the root entry point. | Rewritten concise; detailed dated research moved to `knowledge/research/provider-access.md`. |
| `CHANGELOG.md` | Dated project/documentation history. | Historical checkpoints. | Claimed the directory was not a Git repository, contradicted by the available Git repository and initial commit. | Corrected to say only the initial scaffold commit is available; added this documentation reorganization checkpoint. |

## Knowledge system files

| Original path | Purpose and authority | Information/status | Duplication or conflict found | Action |
|---|---|---|---|---|
| `knowledge/README.md` | Knowledge-system overview and loading hierarchy. | Durable instructions. | Previously directed readers to scan index after reading several files; did not provide progressive loading. | Rewritten with Always / Task-specific / On-demand / Hindsight hierarchy. |
| `knowledge/INDEX.md` | Targeted navigation; not a content authority. | Topic map and approval inventory. | Previously repeated descriptions and empty category status. | Rewritten as task-to-document routing; links to inventory for audit metadata. |
| `knowledge/MEMORY_POLICY.md` | Canonical memory creation/evidence/approval rules. | Durable policy. | Six record types did not explicitly separate type from epistemic status labels. | Rewritten to distinguish record type from Verified fact / Decision / Proposal / Observation / Research / Historical status. |
| `knowledge/AGENT_INTEGRATION.md` | Tool-independent agent workflow. | Durable procedure. | Required reading multiple root docs and all startup documents rather than targeted loading. | Rewritten to match the progressive loading hierarchy. |
| `knowledge/HINDSIGHT.md` | Hindsight's role and agent-use policy. | Durable authority boundary plus dated setup claims. | Prior file/Handoff disagree on 2026-11-26 about package installation/configuration; wording may refer to different layers, but that is unverified. | Rewritten as policy; setup detail and ambiguity preserved; do not assume current runtime state. |
| `knowledge/architecture/current-implementation.md` | Detailed verified current implementation. | Verified current code, dated verification. | Duplicated root status and had chart state that needed resolution. | Updated against source; marked 2026-11-27 and linked topic details. |
| `knowledge/architecture/persistence-and-observations.md` | SQLite/snapshot behavior. | Verified code facts plus dated DB count. | Duplicated schema and snapshot facts in architecture/status. | Moved to `knowledge/architecture/data-model-and-history.md`; detail retained and separated from historical DB counts. |
| `knowledge/architecture/platform-adapters.md` | Current adapter behavior and limits. | Verified code behavior; provider policies are dated research. | Duplicated source catalog and risked implying live provider support. | Retained path, clarified code-vs-live boundary, linked provider research. |
| `knowledge/decisions/README.md` | Decision-record workflow and current decision inventory. | No standalone approved decisions. | None; useful empty category marker. | Retained; it states no standalone decision has been migrated. |
| `knowledge/principles/README.md` | Optional durable principles beyond agent rules. | No separate principles migrated. | Could duplicate `AGENTS.md` if used indiscriminately. | Retained as a scoped landing page; avoid copying root rules. |
| `knowledge/research/README.md` | Research category guide. | Previously asserted `DATA_SOURCES.md` held all detailed research. | Stale after source catalog split. | Updated to route to provider research and roadmap proposal. |
| `knowledge/experiments/README.md` | Experiment-record workflow. | No experiments recorded. | None. | Retained as a concise landing page; no empty experiment files added. |
| `knowledge/incidents/README.md` | Incident-record workflow. | No incidents recorded. | None. | Retained as a concise landing page. |
| `knowledge/observations/README.md` | Observation-record workflow. | Previously said no standalone observations existed. | Became stale once dated inspection record was added. | Updated to list the dated project inspection. |
| `knowledge/open-questions/README.md` | Unresolved-question workflow. | No separate question records migrated. | None material. | Retained as a landing page; root roadmap/handoff link to known follow-ups. |
| `knowledge/sessions/README.md` | Historical session/checkpoint workflow. | No sessions previously recorded. | Risk of duplicating current handoff. | Updated to distinguish current `HANDOFF.md` from dated historical sessions. |
| `knowledge/templates/decision.md` | Decision-record template. | Unapproved by default. | None material. | Retained; now explicitly labels proposal vs approved decision. |
| `knowledge/templates/episodic.md` | Historical experience/session template. | Dated record. | None material. | Retained; added historical status cue. |
| `knowledge/templates/observational.md` | Observation template. | Observation vs interpretation. | None material. | Retained; added epistemic label cue. |
| `knowledge/templates/procedural.md` | Procedure template. | Procedural authority. | Defaulted to `approved`, risking accidental promotion. | Changed default to `proposal`; added approval source/date field. |
| `knowledge/templates/prospective.md` | Future plan/open-question template. | Proposal/assumption. | Could blur planned intent and approved direction. | Retained; added explicit Proposal/Assumption cue. |
| `knowledge/templates/semantic.md` | Verified fact template. | Verified/proposed/historical facts. | None material. | Retained; added epistemic label and date/scope cue. |

## Preserved detailed material and added topic files

| File | Purpose/authority and status | Relationship/action |
|---|---|---|
| `knowledge/DOCUMENTATION_INVENTORY.md` | This dated audit of inspected docs. | Maintain only when the documentation structure changes; it does not own technical claims. |
| `knowledge/architecture/target-architecture.md` | Detailed target architecture; proposal, not approved migration design. | Split from root architecture overview. |
| `knowledge/architecture/data-contract.md` | M2 data concepts to settle; proposal. | New topic file; no exact schema invented. |
| `knowledge/architecture/collection-pipeline.md` | Current ingestion behavior and target reliability direction. | Split current code from planned orchestration improvements. |
| `knowledge/architecture/local-operations.md` | Current local runtime/security/scheduler facts. | Split operational details from architecture overview. |
| `knowledge/research/provider-access.md` | Dated official provider/access research; time-sensitive. | Preserves detailed source catalog; recheck before use. |
| `knowledge/research/product-roadmap-proposal.md` | Detailed objectives/dependencies/acceptance criteria; proposal. | Preserves the original roadmap detail. |
| `knowledge/observations/2026-11-26-project-inspection.md` | Historical DB/environment/early-check observations. | Preserves useful dated values without presenting them as current. |
| `knowledge/sessions/2026-11-26-m15-checkpoint.md` | Historical M1.5 work/results/Git snapshot. | Preserves prior handoff checkpoint. |
| `knowledge/sessions/2026-11-26-hindsight-setup.md` | Historical Hindsight setup/readiness notes. | Preserves old setup detail without asserting current runtime configuration. |

## Instructions outside the repository

| Path | Purpose/authority | Status/action |
|---|---|---|
| `C:\Users\Macilvoy\.codex\RTK.md` | User-level command-output guidance referenced by `AGENTS.md`. | Read during this audit; outside repository and not modified. |

## Inventory limits

`rg --files --hidden` found one repository `AGENTS.md` and no nested `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`, `GEMINI.md`, or `copilot-instructions.md`. Git history has one commit (`3984bd7`, initial scaffold); it cannot verify later application/documentation changes. The inventory reflects files discovered in the working tree and does not assert current database contents.
