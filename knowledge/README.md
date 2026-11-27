# TrendScope Knowledge System

Canonical Markdown and source code are the project's durable authority. Hindsight is optional, supplementary, and rebuildable; it must not override newer evidence.

## Loading hierarchy

1. **Always:** `AGENTS.md` and the relevant concise root entry point (`README.md`, `CURRENT_STATUS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, or `DATA_SOURCES.md`).
2. **Task-specific:** load only the matching topic documents from [INDEX.md](INDEX.md). Read `HANDOFF.md` when continuing active work.
3. **On demand:** detailed research, observations, dated sessions/checkpoints, decisions, experiments, incidents, open questions, and historical setup notes. Do not load these for ordinary unrelated tasks.
4. **Optional retrieval:** use targeted Hindsight `recall` or `reflect`, then verify relevant claims against canonical Markdown and source.

Do not read the entire knowledge base at task start. Root overview files summarize and link to detailed topic files rather than copying them.

## Writing and context use

Follow the STE-inspired writing rules in [MEMORY_POLICY.md](MEMORY_POLICY.md). Read [AGENT_INTEGRATION.md](AGENT_INTEGRATION.md) for the practical Codex loading, Hindsight, and tool-output workflow. Do not reread files already in context unless verification requires it.

## Record labels

Each knowledge document must make its epistemic status clear in its heading/body and frontmatter: **Verified fact**, **Decision**, **Proposal**, **Observation**, **Research**, or **Historical**. A document may contain more than one label when sections are clearly separated. A proposal or target architecture is not an approved decision. See [MEMORY_POLICY.md](MEMORY_POLICY.md).

## Maintenance

- Keep one clear responsibility per file; use repository-relative links.
- Record code paths, evidence, dates, uncertainty, and status. Preserve historical information when superseding it.
- Update [INDEX.md](INDEX.md) after adding, moving, or materially changing a topic file.
- Keep `HANDOFF.md` current and concise; move completed checkpoints to dated session records rather than accumulating them there.
- Do not store secrets, private data, generated indexes, embeddings, or databases in this knowledge base.
