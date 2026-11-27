# Hindsight Usage Policy

## Authority boundary

Canonical TrendScope Markdown and source code remain authoritative. Hindsight is an optional supplementary retrieval/synthesis layer and a rebuildable derived index. Its own database is Hindsight infrastructure, not TrendScope's application database. The application currently uses SQLite; PostgreSQL is only planned for TrendScope. See [current implementation](architecture/current-implementation.md) and [target architecture](architecture/target-architecture.md).

## Use

1. Use targeted `recall` to locate potentially useful memories.
2. Open and verify the cited canonical Markdown/source before acting on recalled claims.
3. Keep current facts, proposals, decisions, observations, research, and dated history distinguishable. Hindsight's fact types do not replace the project's documentation labels or approval status.
4. Retain only reviewed durable facts or concise outcomes. Include canonical relative paths and status. Do not automatically ingest full source trees, Git history, conversations, or sessions.
5. If Hindsight conflicts with canonical files, use the files/source as truth. Correct canonical records transparently before updating derived memory.
6. Do not store credentials, private data, or populated configuration.

## Connection and runtime

Connection endpoints, bank IDs, client support, and runtime availability are deployment-specific. Verify them in the active client/runtime when needed; this document does not assert that a particular Hindsight process is running or configured. Hindsight must not be a TrendScope application dependency.

## Historical status ambiguity

Two 2026-11-26 project notes disagree in wording: the previous version of this file reported an isolated `hindsight-api` package installed, while the contemporaneous `HANDOFF.md` said “No Hindsight or other retrieval infrastructure is installed or configured.” One may have meant the package environment versus a configured/running TrendScope agent integration, but that interpretation is not verified. Current deployment status must be checked in the active environment; neither statement should be generalized into current status.

## Historical setup note

The prior 2026-11-26 setup note recorded an isolated Windows installation target, a pinned Hindsight package, loopback binding, and a local Ollama model requirement. It also recorded the service as not yet started and the model as unselected at that date. This is historical setup context, not a current runtime status. See [the dated setup record](sessions/2026-11-26-hindsight-setup.md).
