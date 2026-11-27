---
id: TS-KB-20261127-data-model-history
title: Current data model and history behavior
type: semantic
status: verified
created_at: 2026-11-26
updated_at: 2026-11-27
source:
  - ../../backend/app/models.py
  - ../../backend/app/database.py
  - ../../backend/app/collectors/service.py
evidence:
  - "Game is uniquely identified by (platform, external_id); current models define games, snapshots, discovery events, watchlists, watchlist links, and collector runs."
  - "_upsert_game() floors collection time to the hour and checks for an existing game/time snapshot."
  - "Game snapshots and watchlist links have cascade-delete relationships/foreign keys."
confidence: high
scope: current-project
related:
  - ./data-contract.md
  - ./target-architecture.md
  - ./collection-pipeline.md
supersedes: []
---

## Verified facts: current schema

The active SQLAlchemy model set defines `Game`, `GameSnapshot`, `DiscoveryEvent`, `Watchlist`, `WatchlistGame`, and `CollectorRun`. `Game` has a uniqueness constraint on `(platform, external_id)`. `GameSnapshot` stores a shared set of nullable metric columns, a collection timestamp, source label, and optional raw JSON.

This is a starter schema, not the planned provider-independent metric contract. It does not model metric definitions/units, quality labels, freshness, collection-item outcomes, or complete provider provenance as separate normalized records. The API snapshot response omits `raw_json`.

The snapshots endpoint uses a row limit rather than cursor/time pagination. It omits raw provenance from its response. These are current API limitations, not statements about what the target API must expose.

## Observation/history limitation

The collection service floors `collected_at` to the hour and checks whether that game/hour snapshot already exists. A second observation in the same hour may therefore be discarded. This is not a record of every collection attempt, and hourly deduplication is not an append-only guarantee.

The ORM relationship from games to snapshots uses `cascade="all, delete-orphan"`; relevant foreign keys also specify `ON DELETE CASCADE`. Current application/database behavior therefore does not enforce immutable history. This conflicts with the **project requirement** that history be append-only; do not describe that requirement as already implemented.

## Historical database inspection

`CURRENT_STATUS.md` records a read-only inspection on 2026-11-26 in which six tables in both the configured and `_BACKUP` SQLite databases had zero rows. These are historical counts only. The configured database was not read during the 2026-11-27 documentation update; do not assume it remains empty. See [the dated inspection note](../observations/2026-11-26-project-inspection.md).

## Planned contract

See [data contract](data-contract.md) for the proposed concepts and [target architecture](target-architecture.md) for storage roles. These documents do not approve a detailed schema, identity formula, import strategy, or migration plan.
