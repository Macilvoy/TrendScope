# Antigravity Hindsight Guidance

Follow [AGENTS.md](AGENTS.md) and [knowledge/HINDSIGHT.md](knowledge/HINDSIGHT.md) as canonical project rules.

- Skip Hindsight when current files in context or targeted reads already answer the question.
- Use targeted Hindsight `recall` only when prior decisions or historical context matter.
- Avoid Hindsight `reflect` for routine coding; use it only for cross-memory synthesis when canonical files and targeted `recall` cannot resolve a question.
- Verify recalled claims against current Markdown and source code before acting.
- Do not retain routine edits or bulk files; retain only reviewed durable outcomes when useful beyond the current turn.
