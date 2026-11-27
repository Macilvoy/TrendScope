# Knowledge and Memory Policy

## STE-inspired writing policy

Use this project policy for clear, compact technical writing. It draws on ASD-STE100 principles but does not claim full ASD-STE100 compliance.

- Write short, direct sentences in active voice.
- Put one instruction in each sentence.
- Keep one topic in each paragraph.
- Use terms consistently throughout a document and across linked documents.
- Remove redundant words and explanations.
- State conditions and expected outcomes explicitly.
- Prefer precise technical terms over vague descriptions.
- Do not repeat information that a linked canonical document already provides.
- Preserve important technical detail, uncertainty, and nuance.
- Apply these rules to agent instructions, implementation plans, task descriptions, handoffs, technical summaries, Hindsight entries, and research summaries.
- Do not force simplified language into source code, API specifications, external quotations, or complex technical explanations when precision requires more detail.

Keep this policy concise. Link to it instead of copying its full rules into other documents.

## Authority

Canonical project Markdown and source code are authoritative. Each root document owns a distinct subject; `knowledge/INDEX.md` routes readers to the relevant source. Hindsight is optional supplementary retrieval/synthesis, not a source of truth or approval system. If Hindsight conflicts with newer files/source, the files/source win.

## Two kinds of labels

Every entry must distinguish both its **record type** and its **epistemic status**:

- Record type: semantic, procedural, episodic, decision, observational, or prospective.
- Epistemic status: verified fact, explicitly approved decision, proposal, observation, research, or historical.

Do not conflate technical verification with user approval. Mark sections clearly when one document contains multiple kinds of information. In particular, a roadmap or target architecture remains a proposal unless the user explicitly approves a specific decision.

## Frontmatter and evidence

Use YAML frontmatter. A common shape is:

```yaml
---
id: TS-KB-YYYYMMDD-short-slug
title: Short descriptive title
type: semantic
status: verified
created_at: YYYY-MM-DD
updated_at: YYYY-MM-DD
source:
  - ../../ARCHITECTURE.md
evidence:
  - "backend/app/main.py: app factory controls table creation and scheduler lifecycle"
confidence: high
scope: current-project
related:
  - ./related-topic.md
supersedes: []
---
```

Use repository-relative paths and line references where useful. `source` identifies the evidence location; `evidence` states what it proves. Date temporary status, inspection counts, research, and checkpoints. Confidence does not replace evidence. Do not cite a file as current evidence if it no longer contains the referenced claim; identify moved/historical source content explicitly.

## Record types

1. **semantic:** durable fact or verified current/target boundary.
2. **procedural:** workflow, policy, or safety rule, with authority and steps.
3. **episodic:** completed work, debugging, incident, or checkpoint; include date, result, remaining state, and lesson.
4. **decision:** a specific authorized choice with approval authority/date, alternatives, rationale, consequences, and history.
5. **observational:** direct observation distinct from interpretation; include method, conditions, and limitations.
6. **prospective:** proposed/future action, dependency, owner if known, and completion condition. Never phrase as implemented fact.

## Status vocabulary

- `verified`: inspectable evidence supports the stated fact, within its date/scope.
- `approved`: an authorized decision, with approving authority and date in the body.
- `proposal`: suggested design/work not approved as a decision.
- `assumed`: working assumption with validation plan.
- `unverified`: evidence is insufficient.
- `disputed`: credible sources conflict; retain both claims and explain.
- `historical`: was true at a specified date/version; do not present as current.
- `obsolete`: retained history linked to a replacement.

Use `approved` only for an authorized choice, not because a fact was technically verified. Use `historical` for dated checkpoint data even if it was verified at the time.

## Maintenance and approval

- Search for duplicates and conflicts before creating a file. Prefer a focused update or move over copying content.
- Keep one responsibility per file. Root summaries should link rather than duplicate detail.
- Correct errors transparently with dated evidence. Do not silently erase history or promote assumptions.
- Do not silently alter an approved decision. A replacement requires explicit approval; retain and link the prior record.
- Agents may add draft observations, research, and session records. User approval is required to approve consequential decisions, replace an approved decision, change fundamental project principles, or delete historical records.
- Never store credentials, tokens, cookies, private data, or populated environment values.
- Update `knowledge/INDEX.md` after material changes; update root `HANDOFF.md` after significant work.

## Hindsight

Retain only curated, reviewed material that is useful beyond the current turn. Include canonical relative paths, status, and date where supported. Never auto-ingest all Markdown/source/Git/conversations. Recall and reflect are retrieval/synthesis aids; verify their output against current canonical files. Hindsight's fact types do not substitute for this policy's status and approval distinctions.
