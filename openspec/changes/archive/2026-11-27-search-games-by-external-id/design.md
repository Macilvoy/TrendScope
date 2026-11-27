# Design

## Context

`GET /api/games` applies `search` to `Game.name` using SQLAlchemy `ilike`. The frontend already searches both `name` and `external_id` within its loaded rows.

## Goals / Non-Goals

**Goals:**

- Align API search with the visible name-or-ID search behavior.
- Keep matching in the database query so existing platform, watched, limit, and offset filters compose.

**Non-Goals:**

- Change frontend loading or pagination.
- Change matching semantics, case handling, or search syntax.

## Decisions

- Apply one SQL `OR` predicate over `Game.name` and `Game.external_id`, using the existing `ilike` pattern for both. This keeps matching behavior consistent and avoids fetching extra rows into application memory.
- Do not change request parameters or response shape. This preserves API compatibility.

## Risks / Trade-offs

- Search terms containing SQL wildcard characters retain existing `ilike` wildcard behavior. This change does not redefine escaping.

## Migration Plan

No schema or data migration is required. Rollback restores the name-only predicate.
