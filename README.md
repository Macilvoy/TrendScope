# TrendScope

TrendScope is a local Windows market-intelligence and development suite for Roblox and Fortnite studios. The repository currently contains an M1 foundation prototype; roadmap modules are not presumed implemented.

## Start here

- [Current implementation status](CURRENT_STATUS.md)
- [Architecture overview](ARCHITECTURE.md)
- [Roadmap and proposed milestones](ROADMAP.md)
- [Provider/source status](DATA_SOURCES.md)
- [Agent handoff](HANDOFF.md)
- [Knowledge navigation](knowledge/README.md)

## Run locally

Requirements: Windows 10/11 x64, Python 3.13, Node.js 20.19+ or 22.12+, and internet access for dependency installation and provider requests.

1. Run `install.bat`.
2. Run `start.bat`.
3. Open the frontend at `http://127.0.0.1:5173`; the API is at `http://127.0.0.1:8000`.

Configure local settings in `backend/.env` using `backend/.env.example` as a placeholder reference. Never commit populated environment files. The browser app window is not a packaged native desktop application.

## Development checks

Install `backend/requirements-dev.txt` from `backend`, then run `python -m pytest` there. Tests should use temporary storage and mocked providers, not the configured application database or live endpoints. Frontend commands are in `frontend/package.json`.

Detailed current behavior, data limitations, source policies, and project plans are maintained in the linked documentation rather than duplicated here.
