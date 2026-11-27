---
id: TS-KB-20261127-platform-adapters
title: Current platform adapter behavior
type: semantic
status: verified
created_at: 2026-11-26
updated_at: 2026-11-27
source:
  - ../../backend/app/collectors/base.py
  - ../../backend/app/collectors/roblox.py
  - ../../backend/app/collectors/fortnite.py
  - ../../DATA_SOURCES.md
evidence:
  - "BaseCollector exposes async discover() and fetch_game(external_id) operations."
  - "RobloxCollector scans nested omni-search payloads best-effort and skips HTTP errors per query."
  - "FortniteCollector requests one islands page of size 100 and fetches a 24-hour metrics endpoint."
confidence: high
scope: current-project
related:
  - ./collection-pipeline.md
  - ../research/provider-access.md
supersedes: []
---

## Verified fact: shared shape

`BaseCollector` currently provides an abstract async `discover()` and `fetch_game(external_id)` contract. Results use a `NormalizedGame` dataclass with platform, external ID, display fields, optional metric/raw dictionaries, and a source label. This is a narrow implementation contract, not the fuller capability/health/error contract planned by the project.

## Verified fact: Roblox

`RobloxCollector` uses public game metadata, favorites, and vote requests. Discovery calls the Roblox omni-search URL with up to 12 configured terms, recursively scans nested dictionaries, and tolerates HTTP errors by skipping individual queries. The adapter itself notes the search response is not a stable, fully documented contract. This code confirms request/parsing behavior only; it does not verify provider permission, live success, quotas, or schema stability.

## Verified fact: Fortnite

`FortniteCollector` requests the first `/islands` page with `size=100`. Game refresh requests island metadata and a `/metrics/24h` path. It normalizes only a small set of recognized aliases and leaves absent or unrecognized values absent. The code does not implement pagination or record an explicit provider schema version.

## Limits and source research

Current adapters do not provide the planned central retry/backoff, rate limiting, pagination, structured per-request outcomes, or complete provenance model. Do not infer live availability from code presence. Source terms, auth, endpoint contracts, and provider limits are dated separately in [provider access research](../research/provider-access.md); verify official documentation before changing or claiming capability.
