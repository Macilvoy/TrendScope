# TrendScope

Local Roblox + Fortnite game intelligence dashboard.

## M1 foundation

- React + TypeScript + Vite dark dashboard
- FastAPI backend
- SQLite database with SQLAlchemy
- APScheduler background collection
- Roblox and Fortnite collector adapters
- Manual refresh, watchlists, game catalog, snapshots, health status
- Windows install/start scripts
- Optional desktop-style launch using the browser in app mode

> Data-source note: Roblox discovery surfaces and some game endpoints are not a stable, fully documented public API. The Roblox adapter is deliberately isolated and conservative. Fortnite Data API access requires an API key; configure it in `.env`. The app starts without credentials. The scheduled pass discovers games and refreshes explicitly watched games (up to 100 per platform). Unsupported/unavailable metrics remain null, never zero.

## Requirements

- Windows 10/11 x64
- Python 3.13
- Node.js 20.19+ or 22.12+
- Internet access for API collection and initial dependency installation

## Quick start

1. Extract the ZIP to a folder such as `C:\TrendScope`.
2. Double-click `install.bat`.
3. Double-click `start.bat`.

The start script launches the backend, frontend and opens a desktop-style browser window if Chrome or Edge is found. Otherwise it opens your default browser.

Frontend: http://127.0.0.1:5173
Backend API: http://127.0.0.1:8000
API docs: http://127.0.0.1:8000/docs

## Configuration

After installation, edit `backend\.env`.

- `FORTNITE_API_KEY`: reserved for future integrations; the official Fortnite Data API is public and does not require a key.
- `ROBLOX_DISCOVERY_ENABLED`: enable/disable the Roblox collector.
- `FORTNITE_DISCOVERY_ENABLED`: enable/disable Fortnite collection.
- `COLLECTION_INTERVAL_MINUTES`: scheduler interval.
- `CORS_ORIGINS`: frontend origin.

Restart `start.bat` after changing settings.

## Current collector behavior

### Roblox
The adapter uses Roblox public game metadata, favorites and votes endpoints, plus keyword discovery through Roblox omni-search. Discovery is best-effort because the search surface is not a stable documented contract. Configure search terms in `ROBLOX_DISCOVERY_QUERIES`. Add games manually by universe ID through the UI/API.

### Fortnite
The adapter uses the official public Fortnite Ecosystem Data API. It discovers the first page of island metadata and can fetch an individual island plus 24-hour aggregate metrics. Historical data from the API is limited to seven days, so TrendScope stores its own snapshots. The collector normalizes only recognizable fields; null means unavailable, not zero.

## Data storage

Database: `data/database/trendscope.db`

Snapshots are append-only. Repeated collection in the same time bucket is deduplicated. UTC timestamps are used throughout.

## API endpoints

- `GET /api/health`
- `GET /api/dashboard/summary`
- `GET /api/games`
- `POST /api/games`
- `GET /api/games/{game_id}`
- `POST /api/games/{game_id}/refresh`
- `GET /api/games/{game_id}/snapshots`
- `GET /api/watchlists`
- `POST /api/watchlists`
- `POST /api/watchlists/{watchlist_id}/games/{game_id}`
- `POST /api/collectors/run`
- `GET /api/collectors/status`

## Desktop-style mode

`start.bat` attempts to launch Chrome/Edge with `--app=http://127.0.0.1:5173`. This is a browser app window, not a separately packaged native executable. A later milestone can package it with Tauri or Electron if desired.

## Important next steps

1. Add and verify current Roblox discovery feeds.
2. Configure a Fortnite Data API key and verify its current schema.
3. Expand normalized metrics as verified source fields become available.
4. Add source-specific rate limits and collection quotas based on actual API policies.
5. Add CSV/XLSX Creator Portal import in a later milestone.
