# Design

## Context

See [proposal.md](proposal.md) for motivation. `NormalizedGame` carries optional platform, external ID, metrics, raw payload, and discovery source. Its metric dictionary has no declared unit, quality, observation time, or failure metadata. The observation contract requires these fields or explicit value states.

## Goals / Non-Goals

**Goals:**

- Keep the mapping deterministic and independent of SQLAlchemy and storage.
- Make expected metrics and collection failures explicit inputs.
- Preserve current Roblox and Fortnite metric meaning in canonical observations.

**Non-Goals:**

- Wire the mapper into `run_platform_collection()` or `refresh_game()`.
- Change collector HTTP requests, swallowed errors, discovery coverage, or `GameSnapshot` writes.
- Persist outcomes or observations, migrate schema, or change APIs.

## Decisions

1. **Place the boundary in `backend/app/collectors/observation_mapping.py`.** It consumes `NormalizedGame` and returns domain contracts. This keeps provider DTO knowledge out of the platform-neutral contract module. An alternative was to add collector fields to `Observation`; that would couple domain contracts to provider implementation.

2. **Use explicit platform metric definitions.** Roblox mappings: `ccu` → `ccu` / `players`; `visits`, `favorites`, `likes`, and `dislikes` → same key / `count`. Fortnite mappings: `peak_ccu` → `peak_ccu` / `players`; `minutes_played` → same key / `minutes`; `minutes_per_player` → same key / `minutes/player`; `plays`, `favorites`, `unique_players`, and `likes` → `plays`, `favorites`, `unique_players`, and `recommendations`, each / `count`. The Fortnite collector currently normalizes `recommendations` to `likes`; the mapper uses platform to restore the distinct canonical key. Alternatives that merge both positive-reaction metrics as `likes` lose provider meaning.

3. **Pass expected metric keys as input.** The mapper emits `missing` for expected keys absent or null in `metrics`. This distinguishes omitted data from metrics the collection did not request. It does not synthesize `unavailable`, because current normalized results carry no explicit unavailable signal. Unknown metric keys are not mapped.

4. **Generate UUID5 observation IDs.** Derive each ID from a fixed TrendScope namespace and `(collection_id, platform, provider_entity_id, canonical_metric_key)`. This gives stable IDs across repeated mapping of the same logical input and distinct IDs across collection IDs. The caller supplies an immutable collection ID and processing timestamp when replaying a collection; a new attempt with a new processing context gets a new collection ID. One value per entity and canonical metric per collection is the assumed grain.

5. **Use processing time only for `processed_at`.** Current `NormalizedGame` does not expose metric timestamps. Leave `observed_at` absent rather than parsing unspecified raw payload shapes. Mark directly reported numeric values `measured`; represent booleans, strings, and non-finite values as `invalid` with diagnostics. Omit raw payload by default.

6. **Build the outcome from explicit result counts and failures.** A small outcome builder accepts collection metadata, successful-item count, and supplied `CollectionFailure` values. No failures means `success`, failures plus successful items means `partial`, and failures with no successful items means `failed`. This handles request and item scope without inventing error details. Current adapters swallow some sub-request failures, so those failures cannot appear until a later collector change passes them in.

## Risks / Trade-offs

- [Metric definitions may not match future provider semantics] → Keep mappings explicit and review official provider documentation before changing or expanding them.
- [Current collectors hide some request failures] → The mapper preserves only supplied failures; collector error reporting remains a separate milestone.
- [Mapping IDs collide if a collection emits multiple values for one metric/entity] → Define one observation per metric/entity/collection; add a source timestamp or series identity before supporting multiple values.
- [Missing observations can be confused with unrequested metrics] → Require expected metric keys from the caller and test absent versus unrequested cases.

## Migration Plan

No schema or production-data migration. Add the isolated mapper and tests. A later approved change can wire it into collection orchestration and address persistence separately.
