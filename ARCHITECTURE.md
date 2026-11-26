# TrendScope Architecture

This document separates the **current M1 prototype** from the **planned target architecture**. Planned components are not present unless explicitly identified as existing.

## Current implementation

```text
React + TypeScript + Vite SPA
        │ HTTP / JSON, hard-coded localhost API base
        ▼
FastAPI app (routes currently in app/main.py)
        ├── SQLAlchemy ORM / SQLite file
        ├── APScheduler BackgroundScheduler (in-process interval jobs)
        └── collector service
              ├── Roblox HTTP adapter
              └── Fortnite HTTP adapter
```

- **Frontend:** `frontend/src/App.tsx`, `api.ts`, and `styles.css`. The dark UI has a dashboard and a shared game-library view. Most navigation destinations are placeholders; the overview chart contains sample values.
- **Backend/API:** `backend/app/main.py` defines the FastAPI application and routes for health, summary, games, snapshots, watchlists, and collection. Startup runs `Base.metadata.create_all()` and starts the scheduler.
- **Database:** SQLAlchemy models use SQLite at `data/database/trendscope.db`. Tables represent games, snapshots, discovery events, watchlists, watchlist links, and collector runs. There is no Alembic environment. Snapshot rows are unique by game and hour-bucket timestamp; this can discard a second observation in the same hour.
- **Collection:** `backend/app/collectors/base.py` defines a small async contract. Roblox and Fortnite adapters parse provider responses; `service.py` upserts game metadata and writes discovery events/snapshots. The service refreshes watched games, up to 100 per platform per pass.
- **Scheduling:** APScheduler runs in the API process, at a configured interval (default one hour, minimum five minutes). Jobs are not stored durably and have no persistent run schedule across restarts.
- **Analytics and AI:** No functioning analytics/intelligence engine or AI provider abstraction exists. The frontend chart is demo data; the `analytics` package is empty.
- **Desktop shell:** Windows batch scripts start Uvicorn and Vite and open a browser. There is no pywebview/native desktop shell.

## Planned target architecture

```text
pywebview Windows shell
        │ serves/opens local React + TypeScript + Tailwind UI
        ▼
React UI ── typed local API client ── FastAPI routers
                                         │
                            application/domain services
                              ├── unified game & topic model
                              ├── collection orchestration
                              ├── deterministic analytics
                              ├── optional AI provider interface
                              └── reports, alerts, creator tools
                                         │
                ┌────────────────────────┴──────────────────────┐
                ▼                                               ▼
       PostgreSQL primary store                      DuckDB + Parquet
       via SQLAlchemy + Alembic                      derived analytics/history
                ▲
                │ normalized, provenance-rich observations
        provider-specific adapters
        Roblox | Fortnite | YouTube | Reddit | Trends | optional TikTok
                ▲
       APScheduler job orchestration
```

### Frontend and backend boundaries

The React application should present the product modules and use a typed client for versioned local API routes. FastAPI routers validate inputs/outputs with Pydantic and call application services. Services own business rules and persistence transactions; they must not depend on UI concerns or provider-specific response shapes. External requests and credentials belong in backend adapters. The local app should bind to loopback by default.

### Primary and historical data

PostgreSQL is the source of truth for registry entities, provider references, collection runs, normalized observations, provenance, user configuration, and authorized creator records. SQLAlchemy models and Alembic migrations define its schema. Observations are immutable; deduplication identity must not collapse distinct observation times. Corrections are appended with links to the superseded record.

DuckDB and Parquet are planned as analytical/derived storage for larger time series and reproducible exports. Define a versioned export schema and rebuild process from primary data. A failure in derived storage must not corrupt the primary database. Before replacing or importing from SQLite, make and verify a backup and validate counts/content on a copy.

### Collection adapters and scheduler

Each provider adapter owns documented request/response parsing and declares supported capabilities, auth mode, freshness, pagination, and applicable policy. The orchestration layer schedules independent jobs, records run and item-level outcomes, and applies bounded concurrency, timeouts, provider-specific rate limiting, retries for transient failures, and backoff. Manual collection uses the same orchestration and audit path. Do not interpret missing fields as zero.

### Analytics and intelligence engines

Deterministic local services derive ranks, growth, breakout signals, topic clusters, cross-platform matches, and comparisons from normalized observations. Each result records its input window, formula/model version, and whether it is measured, derived, estimated, or AI-generated. Product features should show data coverage and freshness so rankings are not presented without context.

### AI provider abstraction

No AI implementation exists yet. Planned AI is optional and sits behind a provider interface supporting local deterministic tools plus opt-in cloud model adapters. No local LLM is required. AI output is stored with provider/model, prompt or method version, timestamp, and source references; it cannot overwrite measured observations or appear as verified fact.

### Data flow

1. APScheduler or a user action creates a collection run.
2. The orchestration service calls the relevant adapter and records outcomes.
3. Adapter payloads are validated and normalized with source, observation time, units, and quality labels.
4. PostgreSQL stores canonical entities and append-only observations.
5. Derived analytical tables/files are refreshed into DuckDB/Parquet and can be rebuilt.
6. API services compute or retrieve intelligence and expose provenance/freshness to the UI.

## Planned modules

Market Intelligence, Discovery & SEO, Topics & Game Intelligence, Social Intelligence, Reports & Comparisons, Development Lab, My Games, and Data & Settings are product goals. The current code implements only a basic game catalog/dashboard foundation; the named UI navigation items are not evidence that those modules exist.
