---
id: TS-SESSION-20261126-hindsight-setup
title: Hindsight setup planning note (2026-11-26)
type: episodic
status: historical
created_at: 2026-11-26
updated_at: 2026-11-27
source:
  - "Pre-reorganization knowledge/HINDSIGHT.md setup section dated 2026-11-26 (details preserved in this record)"
  - ../AGENT_INTEGRATION.md
evidence:
  - "The dated setup note recorded a separate virtual environment/data directory, Hindsight version, intended loopback endpoint, and service/model readiness state."
confidence: medium
scope: historical-setup
related:
  - ../HINDSIGHT.md
supersedes: []
---

## Historical setup record

The 2026-11-26 Hindsight setup note described an **optional** Windows-native Hindsight service, isolated from TrendScope's app environments. It recorded `hindsight-api==1.3.0` in `.hindsight-venv/`, service data/cache under ignored `.hindsight-data/`, and intended loopback-only API/MCP binding. It listed `trendscope-project` as the intended bank ID. These details describe that setup note, not verified current runtime configuration.

The prior note's recreation command was:

```powershell
py -3.13 -m venv .hindsight-venv
& .\.hindsight-venv\Scripts\python.exe -m pip install --cache-dir .hindsight-data\pip-cache hindsight-api==1.3.0
```

The note also said the install had a large dependency footprint (about 1.6 GB at the time), the service had not yet been started, an exact local Ollama model had not been selected/reached, and the startup script should not download a model automatically. Recheck the supported package/version and current configuration before using these commands.

## Lesson and boundary

Keep Hindsight separate from TrendScope runtime dependencies and application storage. Do not infer TrendScope architecture from Hindsight's embedded PostgreSQL or model provider. The enduring agent rules are in [Hindsight Usage Policy](../HINDSIGHT.md); canonical TrendScope code/docs take precedence.
