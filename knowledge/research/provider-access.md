---
id: TS-RESEARCH-20261126-provider-access
title: Provider access and policy research
type: research
status: dated-research
created_at: 2026-11-26
updated_at: 2026-11-27
source:
  - ../../DATA_SOURCES.md (pre-reorganization catalog)
  - official provider links listed below
evidence:
  - "The source catalog records official documentation review on 2026-11-26 and explicitly marks endpoint-specific/current behavior limitations."
confidence: medium
scope: project
related:
  - ../../DATA_SOURCES.md
  - ../architecture/platform-adapters.md
  - ../architecture/collection-pipeline.md
supersedes: []
---

## Research status and limits

**Research date:** 2026-11-26. This preserves the dated source research formerly maintained in root `DATA_SOURCES.md`. Policies and quotas are time-sensitive; recheck official documentation before implementation or claims. A source being listed does not mean TrendScope has access or an implementation.

## Roblox public experience metadata

- **Current code:** requests public game metadata, favorites, and vote fields through `games.roblox.com/v1/games` and related paths. Calls send no credential. Actual response fields and endpoint suitability require verification.
- **Official context reviewed:** Roblox recommends documented Open Cloud API-key/OAuth interfaces for production. [Open Cloud reference](https://create.roblox.com/docs/cloud)
- **Limits:** no endpoint-specific rate limit was verified for these current calls. Roblox documents endpoint-specific limits and possible additional undocumented limits; handle 429 and inspect response headers. [Rate-limit guidance](https://create.roblox.com/docs/cloud/reference/rate-limits)
- **History:** the current calls do not provide a historical series; TrendScope must store its own observations if this source is used.
- **Status:** partial adapter, live behavior and terms unresolved.

## Roblox discovery/search

- **Current code:** unauthenticated `https://apis.roblox.com/search-api/omni-search`; recursive best-effort parser; up to 12 configured keywords per scheduled pass.
- **Evidence status:** no supported production contract verified. Exact limits, permitted automated use, pagination, and historical availability require research.
- **Status:** unstable/best-effort surface; provider policy unresolved. Do not imply a supported public API.

## Fortnite public Data API

- **Official overview reviewed 2026-11-26:** Epic describes the Data API as public and unauthenticated, for public/discoverable islands. It describes aggregate island metrics including playtime, plays, favorites, recommendations, peak CCU, unique players, and retention. [Epic overview](https://dev.epicgames.com/documentation/fortnite/using-fortnite-data-api-in-fortnite?lang=en-US)
- **Current code:** requests island list, individual metadata, and a 24-hour metrics path; discovery asks for one page (`size=100`); the adapter recognizes limited field aliases.
- **Limits reported in reviewed docs:** 10-minute, one-hour, and 24-hour intervals; history up to seven days; basic rate limiting. Exact limits and exact endpoint schemas were not verified.
- **Status:** partial adapter; authentication statement has dated official support; live response paths/schemas/limits need recheck.

## Fortnite Creator Portal private analytics

- No integration exists. Supported API/export method, authorization, scopes, retention, and permitted uses require official review.
- Do not automate portal access or reuse browser sessions without explicit policy support and user authorization.
- Public Data API access is distinct from private creator analytics.

## YouTube Data API (candidate)

- Candidate public video/channel metadata for discoverability context; not a direct measure of game performance.
- Official YouTube Data API v3 uses API keys for public data and OAuth for user-specific resources. [Search list reference](https://developers.google.com/youtube/data/reference/rest/v3/search/list)
- The source review recorded a 10,000 units/day default for most methods and a separate 100 calls/day default bucket for `search.list`, costing one unit per call. Quotas vary by project/method and pagination consumes calls. [Quota calculator](https://developers.google.com/youtube/data/determine_quota_cost?hl=en)
- No general historical trend archive; snapshots would be TrendScope-derived. **Not implemented.**

## Reddit Data API (candidate)

- Candidate public discussions/posts/comments for topic research, subject to API access and content rules.
- Current Reddit guidance reviewed required registered OAuth access and said unauthenticated traffic is blocked. [Reddit Data API Wiki](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki)
- The review recorded a 100 queries/minute per OAuth client ID average over ten minutes and a recommendation to routinely remove deleted user content, including a 48-hour cleanup recommendation. Recheck current rate/retention rules before use.
- Historical retrieval depth is endpoint-dependent. **Not implemented.**

## Google Trends (candidate)

- Relative search interest can inform demand, but is not absolute search volume.
- Google documentation reviewed described a Trends API alpha requiring application/early access, with a rolling five-year window and daily/weekly/monthly/yearly aggregation. [Google Trends API alpha](https://developers.google.com/search/apis/trends)
- No TrendScope access is recorded. General availability and quotas require recheck. **Not implemented.**

## TikTok Research Tools/API (candidate)

- Official research tools require eligibility, application, and project approval. The reviewed official materials said commercial users/creators were not eligible for Research Tools; a developer account alone is insufficient. [Research API](https://developers.tiktok.com/products/research-api/) · [FAQ](https://developers.tiktok.com/docs/en/research-api-faq/)
- Scope, retention, quotas, and regional eligibility require current verification; no scraping workaround. **Not implemented; likely unavailable for the documented commercial use case under these research tools.**

## Cross-provider provenance policy

- Record provider, endpoint/method, UTC observation time, collection run, response/schema version where available, metric unit, and quality classification.
- Separate public market observations from authorized private creator analytics.
- Label provider-reported values versus derived ratios/ranks/forecasts/AI summaries. Preserve method/version and sources.
- Missing, inaccessible, stale, or unverified values remain null/unknown; never substitute zero.
- Before enabling scheduled collection, record current source terms, quotas, retention/deletion requirements, and official-document review date.
