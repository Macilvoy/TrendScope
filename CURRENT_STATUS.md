# TrendScope Current Status

**Inspection date:** 2026-11-26
**Scope:** Source, documentation, environment, and database inspection. No application, collector, migration, dependency installation, or database write was performed. Documentation files were updated separately; application code and data remain untouched.

## Executive summary

TrendScope is currently an M1 foundation prototype: a local FastAPI service, a React/Vite dark dashboard, a SQLAlchemy SQLite database, two best-effort platform adapters, and an APScheduler interval job. It supports basic game listing/creation, watch toggles, watchlists, manual collection, manual refresh, and collector status endpoints.

It is not yet the product described in the handover. PostgreSQL, DuckDB/Parquet analytics, Alembic migrations, a normalized provider-independent metric/provenance model, retry/rate-limit controls, analytics, AI, and most product modules are absent. The UI's navigation overstates implementation: most destinations render the same game library, while the overview chart uses explicitly labeled demo data.

The configured Python virtual environment is Python **3.13.2** and contains the core backend dependencies. The system `python` command resolves to Python **3.14.2**, so the Windows launch/install scripts correctly use the Python launcher and `.venv` rather than that global interpreter. The active SQLite database contains six expected tables and **zero records** in each. A corresponding `_BACKUP` database was inspected read-only and also has zero records; database files were not altered.

No service was listening on ports 8000 or 5173 at inspection time, so application behavior could not be confirmed against a running instance. The placeholder Python test passed under system Python 3.14.2; the project virtual environment does not include pytest. A no-emit TypeScript check passed. A Vite production build was not run because it writes generated build files into the project.

## Project inventory and actual implementation

### Backend

- **Framework:** FastAPI, started by `uvicorn app.main:app` from `backend`.
- **Entry point:** `backend/app/main.py`. Creates tables with `Base.metadata.create_all()` at startup, configures CORS, mounts API routes directly in the entrypoint, and starts/stops the scheduler through FastAPI lifespan.
- **Persistence:** SQLAlchemy ORM in `backend/app/models.py`, engine/session setup in `backend/app/database.py`.
- **Settings:** `pydantic-settings`, `.env` located at `backend/.env` (values intentionally not reproduced here), with an example at `backend/.env.example`.
- **Scheduler:** APScheduler 3 `BackgroundScheduler`, interval jobs per provider in `backend/app/scheduler.py`. Jobs are registered at process startup and execute in-process; this is not a durable/persistent job store.
- **Collectors:** `backend/app/collectors/{base,roblox,fortnite,service}.py`. A minimal abstract adapter shape is present, with platform-specific async HTTP clients and shared upsert/collection service.
- **Other package areas:** `backend/app/analytics`, `backend/app/imports`, and `backend/app/api/routes` contain only package initializer files; no analytics/import implementation or separately organized route modules was found.
- **Dependencies declared:** FastAPI, Uvicorn, SQLAlchemy, Alembic, APScheduler, HTTPX, Pydantic Settings, and python-dotenv. Alembic is declared/installed but no migration environment or revisions were found.

### Frontend

- **Framework/build:** React 18 + TypeScript + Vite 6, with Recharts and Lucide icons. The UI is a dark single-page application with responsive CSS.
- **Data access:** `frontend/src/api.ts` calls a hard-coded `http://127.0.0.1:8000/api` base URL.
- **Implemented UI actions:** fetch dashboard summary/games/health, add a manually entered game, invoke collection, and toggle a game's watch flag. It polls the read endpoints every 30 seconds.
- **Placeholder UI:** navigation names include Trend Radar, explorers, cross-platform, mechanics, watchlists, My Islands, alerts, and settings, but only Overview/Trend Radar have a distinct overview rendering; other destinations display the same game library. The plotted series is hard-coded demo data. There are no working reports, alert controls, SEO, social, AI, or development lab screens.
- **Frontend dependencies are present:** `frontend/node_modules/.bin/vite.cmd` exists. Build status was not checked by running a build.

### Project structure map

```text
TrendScope/
├── install.bat, start.bat, stop.bat   # Windows setup and browser-based launch/stop instructions
├── README.md                          # M1 usage notes and endpoint/source claims
├── CURRENT_STATUS.md                  # This inspection report
├── AGENTS.md                          # Persistent agent and handoff instructions
├── ARCHITECTURE.md                    # Existing versus planned architecture
├── ROADMAP.md                         # Planned phases and acceptance criteria
├── DATA_SOURCES.md                    # Source catalog and verification status
├── CHANGELOG.md                       # Chronological project change notes
├── HANDOFF.md                         # Current development checkpoint
├── backend/
│   ├── requirements.txt
│   ├── tests/test_smoke.py             # Placeholder assertion only
│   └── app/
│       ├── main.py, config.py, database.py, models.py, schemas.py
│       ├── scheduler.py, scheduler_jobs.py
│       ├── collectors/{base,roblox,fortnite,service}.py
│       ├── analytics/__init__.py       # Empty package
│       ├── api/routes/__init__.py      # Empty package; routes live in main.py
│       └── imports/__init__.py         # Empty package
├── frontend/
│   ├── package.json, package-lock.json, vite.config.ts, tsconfig.json
│   └── src/{App.tsx,api.ts,main.tsx,styles.css}
├── data/database/                      # Active SQLite DB and WAL/SHM sidecars
├── .venv/                              # Python 3.13.2 environment (ignored)
├── frontend/node_modules/              # Installed Node dependencies (ignored)
└── _BACKUP/                            # Parallel copy, including empty SQLite DB
```

No pywebview launcher/module, Tailwind configuration/dependency, PostgreSQL configuration, Alembic environment, Playwright setup, or actual analytics/import modules were found.

### Database and user data

- **Configured database:** `data/database/trendscope.db` (SQLite), resolved relative to project root. SQLite WAL mode, foreign keys, and a 5-second busy timeout are enabled.
- **Tables found:** `games`, `game_snapshots`, `discovery_events`, `watchlists`, `watchlist_games`, and `collector_runs`.
- **Read-only counts:** all six tables have zero rows in the active DB. All six also have zero rows in `_BACKUP/data/database/trendscope.db`.
- **Files:** active and backup DB files are each 81,920 bytes. WAL files were zero bytes at inspection; SHM files were present. Database and sidecar files were only read; no checkpoint, schema creation, or write operation was performed.
- **Snapshot behavior:** snapshots have a unique `(game_id, collected_at)` constraint and the collector buckets timestamps to the hour. Thus, collection in the same hour is deduplicated; snapshots do not represent every collection attempt. Model relationships use delete cascades, and no append-only enforcement protects historical rows from application deletion or future migrations.
- **Backup note:** `_BACKUP` is a parallel copy of the project including an empty SQLite DB, not evidence of a tested restore process. It should be treated as a backup artifact and left intact.

### Installed environments

- **Project virtual environment:** `.venv`, Python **3.13.2**. Installed versions include FastAPI 0.165.0, Uvicorn 0.54.0, SQLAlchemy 2.1.9, APScheduler 3.11.3, HTTPX 0.28.1, Pydantic 2.14.4, and Pydantic Settings 2.16.3. DuckDB 1.5.6, PyArrow 24.0.0, Alembic 1.20.1, and psycopg 3.3.9 are also installed, but DuckDB/Arrow/Postgres/Alembic are not wired into the current application. The checked-in requirements file specifies broad version ranges rather than locking these installed versions.
- **System Python:** `python` resolves to `C:\Python314\python.exe`, Python 3.14.2. It has many unrelated packages, including FastAPI, but is not the intended project environment.
- **Frontend runtime:** Node v24.13.0 and npm 11.8.0. Package lock and `node_modules` exist.
- **Launch setup:** `install.bat` requires the Python 3.13 launcher, creates `.venv`, installs backend requirements, and installs frontend dependencies. `start.bat` starts Uvicorn and Vite in separate console windows and opens the local frontend URL. It does not perform a readiness/health check beyond fixed waits. `stop.bat` instructs the user to close those consoles.

## API and collector behavior

### API routes observed

- `GET /api/health`
- `GET /api/dashboard/summary`
- `GET|POST /api/games`
- `GET /api/games/{game_id}`
- `GET /api/games/{game_id}/snapshots`
- `POST /api/games/{game_id}/refresh`
- `POST /api/games/{game_id}/watch`
- `GET|POST /api/watchlists`
- `POST /api/watchlists/{watchlist_id}/games/{game_id}`
- `GET /api/collectors/status`
- `POST /api/collectors/run`

Notable limitations/bugs found in source:

- `/api/health` always reports `fortnite_api_configured: True`, regardless of settings or connectivity. README wording also contradicts itself about whether a Fortnite key is required/reserved.
- The core API has no authentication, authorization, explicit request throttling, or API versioning. This is a local-only prototype and should not be exposed beyond loopback as-is.
- `GET /api/games/{id}/snapshots` does not paginate by cursor/time and does not return raw provenance fields.
- The normalized snapshot schema has platform metrics mixed into a single table and lacks units, metric definitions, collection status/freshness, estimates, AI attribution, and provider-specific provenance beyond a string source/raw JSON.
- The `is_active` model field is not included in output or exposed for management. Watchlists can be listed/created/linked, but there is no endpoint to inspect their member games or remove members.
- No delete endpoint was found, but ORM cascades permit destructive deletion if later code adds it without a history-preservation policy.

Collectors:

- Roblox discovery uses `https://apis.roblox.com/search-api/omni-search` with configured search terms and recursively scans an undocumented/unstable response. HTTP failures are skipped silently for each query. Per-game reads use Roblox games metadata, favorites, and votes URLs. This has no retry/backoff, explicit rate limiter, paging strategy, or persisted per-request failure details. Discovery's CCU may be captured, but watched games are what the scheduled job explicitly refreshes.
- Fortnite discovery requests only the first `/islands?size=100` page. Refresh requests island metadata and a 24-hour metrics endpoint, normalizing a small set of recognized field aliases. There is no pagination or recorded source schema/version. The `FORTNITE_API_KEY` setting is not used by the HTTP client.
- A scheduled pass discovers provider results, upserts metadata/events, then refreshes at most 100 watched games per provider. The in-process interval jobs have `max_instances=1`; default interval is 60 minutes, clamped to at least 5. There is no persistent job store, startup catch-up, retry policy, jitter, or per-provider quota tracking.
- The collection service commits run creation and portions of collection as it goes. A broad provider exception rolls back the current transaction, records a run error, and returns an error object; watched refresh errors are logged and skipped. Error handling is not sufficiently granular to distinguish transport, schema, quota, or permanent errors.
- Manual game refresh does not create a `CollectorRun` record. `_upsert_game` updates metadata and always adds a discovery event even for a refresh of an existing game. Historical snapshot time is floored to an hour, and an existing row in that hour is left untouched.

## Product/architecture comparison

| Requirement | Current status | Gap / implication |
|---|---|---|
| Local Windows app, Python 3.13 | Partially present | `.venv` meets Python target; launch scripts target Windows. App is browser-based, not packaged desktop software. |
| Dark desktop-style UI | Partially present | Dark responsive browser SPA works in concept; no native shell and multiple sections are placeholders. |
| FastAPI + React/TypeScript | Present at foundation level | Basic API and single-page shell exist. |
| PostgreSQL + DuckDB + Parquet | Not implemented | Runtime DB is SQLite; DuckDB/Arrow are only installed, with no analytical store or Parquet pipeline. |
| SQLAlchemy + Alembic | Partial | ORM models exist; tables are created directly at startup. No Alembic migration history. |
| Scheduled and manual collection | Partial | Interval scheduler and manual endpoint exist, but scheduled jobs are process-local and reliability controls are thin. |
| Platform-independent normalized registry | Partial | `Game(platform, external_id, ...)` gives a rudimentary shared registry; metric semantics and provider contracts are not sufficiently normalized. |
| Historical snapshots never overwritten | Partial / unsafe | Hourly deduplication avoids duplicate rows but is not a robust immutable history policy; database/application do not enforce append-only history. |
| Independent collectors | Partial | Roblox/Fortnite adapters are separate files but share a narrow contract with no formal capabilities, health, quotas, or provider error model. |
| Source provenance and freshness | Partial | Source label, raw JSON, and timestamps exist on snapshots; freshness/status is not surfaced consistently and discovery metadata provenance is thin. |
| Measured vs estimated vs AI-generated | Missing | No value quality classification or AI features/providers exist. |
| Retry/error handling | Incomplete | Basic exception capture/logging only; no retry/backoff/rate policy or detailed collection result model. |
| Automated tests | Missing in practice | Sole test is `assert True`; no API, DB, collector, scheduler, migration, or UI tests. |
| Apache ECharts | Not implemented | UI uses Recharts. |
| Hybrid local/cloud AI | Not implemented | No provider interface, credentials, models, or AI workflows. |
| Core modules (Market, Discovery/SEO, Topics, Social, Reports, Dev Lab, My Games, Data/Settings) | Mostly missing | Only a basic overview and shared game library; labels are not equivalent to functional modules. |

## Roadmap assessment

- **M1 — foundation:** Partially achieved. Basic launch scripts, API, SPA, ORM, local persistence, manual actions, and interval collection exist. Operational verification, meaningful automated tests, dependable startup, and complete error/health reporting remain gaps.
- **M2 — data infrastructure, unified registry, collectors, snapshots:** Not complete. There is a starter registry and two adapters, but no PostgreSQL, DuckDB/Parquet layer, migrations, robust collector contracts, pagination, reliability controls, immutable snapshot policy, or data quality/provenance model.
- **M3 — market analytics/timeline:** Not implemented. The overview graph is sample data, not calculated from snapshots.
- **M4 — topic intelligence:** Not implemented.
- **M5 — reports and alerts:** Not implemented.
- **M6 — SEO intelligence:** Not implemented.
- **M7 — social intelligence:** Not implemented.
- **M8 — Development Lab:** Not implemented.
- **M9 — studio collaboration/authorized creator integrations:** Not implemented.

## Architecture and maintenance concerns

1. `Base.metadata.create_all()` is not a migration strategy and will not safely evolve deployed schemas. No migration files or backup/migration workflow exist.
2. SQLite is the only active persistence path and is incompatible with the target PostgreSQL/DuckDB analytical architecture without a planned data-preserving transition.
3. Collector upsert logic is tightly coupled to ORM models and snapshot storage. A platform-neutral metric catalog and provider provenance contract should precede broad collector expansion.
4. Snapshot deduplication by exact UTC hour conflicts with requirements for reliable collection history: repeated reads in the hour are discarded, with no collection-attempt record for each game refresh.
5. Scheduler state lives only in the app process; restarting resets the schedule. Multiple Uvicorn workers could duplicate scheduler activity.
6. HTTP clients have timeouts but no centralized retry, concurrency/rate limiting, structured metrics, or provider policy documentation in the code.
7. The frontend mixes navigation, pages, API calls, and dashboard data in one component. Most nav labels are nonfunctional, and demo chart values can be mistaken for platform facts despite the explanatory note.
8. README contains outdated/contradictory Fortnite API-key claims, overstates functional coverage, and should be reconciled with actual verified official API restrictions before relying on collector behavior.
9. The code contains visible text-encoding artifacts (for example, malformed em dash/ellipsis characters) in frontend strings, which degrade the UI.
10. No Git metadata was present at the project root during inspection, limiting change-history and provenance review.

## Existing test/check results

- **Python test suite:** `python -m pytest -q -p no:cacheprovider --basetemp C:\Temp\trendscope-pytest backend\tests` using system Python 3.14.2 — **1 passed**. The only test is `test_placeholder_smoke`, which asserts `True`; this result establishes only that pytest can collect/run that trivial test. `.venv` does not contain pytest, so the project environment cannot run the suite as configured.
- **Frontend static type check:** `frontend/node_modules/.bin/tsc.cmd --noEmit --incremental false -p frontend/tsconfig.json` — **passed**. This checks TypeScript, not Vite bundling or browser behavior.
- **Vite production build:** not run because it generates `frontend/dist` files, contrary to the inspection-only/no-project-file-changes constraint.
- **Live API/UI checks:** not run because the app was not already running. Starting FastAPI executes `Base.metadata.create_all()` and enables scheduled collectors, which would write/create state. No listeners were found at ports 8000 or 5173.
- **Database inspection:** SQLite opened in read-only URI mode. No migrations, checkpoints, repairs, or writes were performed.

## Recommended roadmap and exact next steps

The best next milestone is **M2 data infrastructure**, preceded by a short M1 hardening slice. Analytics and collection features depend on reliable identity, immutable history, migration safety, and data provenance.

### M1 hardening (small prerequisite tasks)

1. Make the test command reproducible in the Python 3.13 project environment; replace the placeholder with isolated API/schema/database tests that use temporary databases.
2. Separate app construction from lifespan side effects so API tests can run without starting scheduler jobs; add explicit opt-in scheduler startup for tests.
3. Correct health/config reporting and align README statements with actual settings and verified provider behavior.
4. Fix frontend mojibake and replace misleading “ready/connected” indicators with actual service/collector status.

### M2, sequenced into testable tasks

1. **Data contract:** specify canonical platform/game identity, metric definitions/units, timestamps, provider/source provenance, quality (`measured`, `estimated`, `AI-generated`), and freshness/status semantics. Add contract tests before changing storage.
2. **Migration safety:** establish Alembic migrations and a documented backup/restore procedure. Take a verified backup before any migration; test migration and rollback/restore against a copy of the current SQLite file. Preserve the original DB and `_BACKUP` untouched.
3. **Relational registry:** implement SQLAlchemy models and PostgreSQL configuration for games, providers, collection attempts, and immutable metric snapshots. Add migration tests and uniqueness/idempotency tests. Decide and document a one-way or staged SQLite data import, even though current tables are empty.
4. **Collector contract:** formalize discover/fetch capabilities, structured results/errors, pagination, timeouts, retry/backoff, rate limiting, and per-provider configuration. Unit-test response normalization with saved fixtures and failure cases; verify endpoint policies against official provider docs at implementation time.
5. **Snapshot pipeline:** replace hourly drop-on-duplicate behavior with an explicit append-only event/snapshot policy; keep deduplication keys separate from observation time. Test repeated observations, same-bucket writes, partial metric responses, and provenance retention.
6. **Analytical store:** introduce DuckDB/Parquet as a derived analytical layer with reproducible exports and schema/version metadata; test refresh/rebuild from canonical records and ensure analytical failures cannot corrupt primary data.
7. **Scheduler operations:** persist job configuration/state as appropriate, add startup/shutdown and overlap tests, run history with per-provider/per-game outcomes, and verify manual refresh shares the same instrumentation.
8. **UI data integrity:** replace demo graph values with API-backed empty/loading/error states; add real collector freshness and provenance display and tests for the corresponding API contracts.
9. **End-to-end acceptance:** add Playwright coverage only after stable API fixtures and pages exist; cover initial empty state, adding/watching a game, collection failure, and snapshot timeline display.

Once these foundations pass, proceed to **M3 market analytics/timeline**, then M4 Topics, M5 Reports/Alerts, M6 SEO, M7 Social, M8 Development Lab, and M9 authorized creator integrations/collaboration. Keep external integrations gated by documented official access rules and user authorization.

## Inspection limits and next work

- The app was not running on ports 8000 or 5173; no live endpoint or visual interaction was verified. Per the instruction to inspect first without changing anything and avoid data changes, the app was not started because startup invokes `create_all()` and starts scheduled collectors.
- The Python test and TypeScript checks above are narrow. The existing Python test is only a placeholder; the full frontend bundle and browser behavior remain unverified.
- Official source documentation was checked for Roblox Open Cloud/rate-limit guidance, Fortnite Data API summary, YouTube Data API quota, Reddit Data API policies, Google Trends API alpha, and TikTok Research Tools eligibility when preparing `DATA_SOURCES.md`. This did not verify live TrendScope calls, current response schemas for the exact collector endpoints, or endpoint-specific limits for the Roblox legacy/search endpoints and Fortnite API; those remain research items.
- Before M2 implementation, agree a migration and backup/restore approach that preserves the existing SQLite database, define append-only snapshot semantics and provenance/quality fields, document provider contracts and quotas from official sources, then build tests around migrations, normalized writes, and collector failure paths.
