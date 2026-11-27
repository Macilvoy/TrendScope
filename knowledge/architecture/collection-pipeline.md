---
id: TS-KB-20261127-collection-pipeline
title: Collection pipeline and reliability boundaries
type: semantic
status: verified
created_at: 2026-11-27
updated_at: 2026-11-27
source:
  - ../../backend/app/collectors/base.py
  - ../../backend/app/collectors/observation_mapping.py
  - ../../backend/app/collectors/roblox.py
  - ../../backend/app/collectors/fortnite.py
  - ../../backend/app/collectors/service.py
  - ../../backend/app/scheduler.py
  - ../../backend/app/main.py
  - ../../backend/tests/test_collector_failures.py
  - ../../backend/tests/test_collection_pipeline.py
  - ../../ARCHITECTURE.md
evidence:
  - "run_platform_collection() creates a CollectorRun, discovers games, upserts metadata/events, then refreshes watched games up to 100 for that platform."
  - "refresh_game() fetches and upserts one game without creating a CollectorRun."
  - "The production service maps normalized results before projecting metrics into existing snapshots and uses structured failures for collection outcomes."
  - "scheduler.py registers in-process interval jobs with max_instances=1."
confidence: high
scope: current-project
related:
  - ./platform-adapters.md
  - ./data-model-and-history.md
  - ./data-contract.md
supersedes: []
---

## Verified current behavior

Scheduled and manual platform collection call `run_platform_collection()`. It creates a platform `CollectorRun`, discovers provider results, upserts game metadata and discovery events, then refreshes up to 100 watched games for that platform. Refresh exceptions for watched games are logged and skipped; a broader exception records a run error. The service commits at multiple points while processing.

The scheduler runs in the API process. It schedules enabled platform jobs at a configured interval (default 60 minutes, minimum five) and uses `max_instances=1`. Job schedule state is not persisted across restarts.

Manual per-game refresh calls `refresh_game()` directly and does not create a `CollectorRun`. Upserts also add a discovery event when refreshing an existing game. Snapshot writes use the hourly bucket described in [data model/history](data-model-and-history.md).

The database-independent [observation mapper](data-contract.md#verified-fact-normalized-collector-mapping) now runs before existing snapshot writes. It projects values into the same hourly bucket and columns; observation records are not persisted. Roblox search/favorites/votes and Fortnite metrics HTTP failures flow into collection outcomes. Partial scheduled runs use `CollectorRun.status = "partial"` and retain details in `CollectorRun.error`; all-failed runs keep legacy status `"error"`. Manual refresh logs failure details and keeps its boolean API response.

## Current reliability limits

Adapters have per-client timeouts but no shared retry/backoff, explicit rate limiter, bounded-concurrency orchestration, pagination contract, or structured per-item result model. Error details do not consistently distinguish transport, provider schema, quota, and permanent failures. Code presence does not verify live availability; provider details are in [platform adapter notes](platform-adapters.md) and [dated provider research](../research/provider-access.md).

## Target direction (proposal)

The target is to route scheduled and manual collection through the same orchestration/audit path, with explicit capabilities, pagination, timeouts, provider-specific rate handling, retries for transient failures, bounded concurrency, and run/item outcomes. This is proposed work, not current behavior. Define the [data contract](data-contract.md) before changing collection persistence.
