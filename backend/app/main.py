import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc, func, or_, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from .config import settings
from .database import (
    Base,
    engine as default_engine,
    ensure_sqlite_parent,
    get_db,
    session_factory_for,
)
from .models import CollectorRun, Game, GameSnapshot, Watchlist, WatchlistGame
from .schemas import GameCreate, GameOut, WatchlistCreate, WatchlistOut
from .scheduler import start_scheduler, stop_scheduler
from .collectors.service import refresh_game, run_platform_collection

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

router = APIRouter()


@router.get("/api/health")
def health(db: Session = Depends(get_db)):
    db.execute(select(1))
    return {
        "status": "ok",
        "app": settings.app_name,
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "database": "connected",
        "collectors": {
            "roblox": {
                "enabled": settings.collection_enabled
                and settings.roblox_discovery_enabled
            },
            "fortnite": {
                "enabled": settings.collection_enabled
                and settings.fortnite_discovery_enabled,
                "authentication_required": False,
            },
        },
    }


@router.get("/api/dashboard/summary")
def dashboard_summary(db: Session = Depends(get_db)):
    total = db.scalar(select(func.count(Game.id))) or 0
    roblox = db.scalar(select(func.count(Game.id)).where(Game.platform == "roblox")) or 0
    fortnite = db.scalar(select(func.count(Game.id)).where(Game.platform == "fortnite")) or 0
    watched = db.scalar(select(func.count(Game.id)).where(Game.is_watched.is_(True))) or 0
    latest = db.scalars(select(Game).order_by(desc(Game.last_seen_at)).limit(8)).all()
    return {
        "total_games": total,
        "roblox_games": roblox,
        "fortnite_islands": fortnite,
        "watched_games": watched,
        "latest_games": [
            GameOut.model_validate(item).model_dump(mode="json") for item in latest
        ],
    }


@router.get("/api/games", response_model=list[GameOut])
def list_games(
    platform: str | None = Query(default=None, pattern="^(roblox|fortnite)$"),
    search: str | None = None,
    watched: bool | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Game)
    if platform:
        stmt = stmt.where(Game.platform == platform)
    if search:
        search_pattern = f"%{search}%"
        stmt = stmt.where(
            or_(Game.name.ilike(search_pattern), Game.external_id.ilike(search_pattern))
        )
    if watched is not None:
        stmt = stmt.where(Game.is_watched.is_(watched))
    return db.scalars(
        stmt.order_by(desc(Game.last_seen_at)).limit(limit).offset(offset)
    ).all()


@router.post("/api/games", response_model=GameOut)
def create_game(payload: GameCreate, db: Session = Depends(get_db)):
    existing = db.scalar(
        select(Game).where(
            Game.platform == payload.platform,
            Game.external_id == payload.external_id,
        )
    )
    if existing:
        raise HTTPException(409, "This game is already in the database.")
    game = Game(**payload.model_dump())
    db.add(game)
    db.commit()
    db.refresh(game)
    return game


def snapshot_dict(snapshot):
    if snapshot is None:
        return None
    return {
        "id": snapshot.id,
        "game_id": snapshot.game_id,
        "collected_at": snapshot.collected_at,
        "ccu": snapshot.ccu,
        "visits": snapshot.visits,
        "plays": snapshot.plays,
        "favorites": snapshot.favorites,
        "likes": snapshot.likes,
        "dislikes": snapshot.dislikes,
        "minutes_played": snapshot.minutes_played,
        "minutes_per_player": snapshot.minutes_per_player,
        "unique_players": snapshot.unique_players,
        "peak_ccu": snapshot.peak_ccu,
        "source": snapshot.source,
    }


@router.get("/api/games/{game_id}")
def get_game(game_id: int, db: Session = Depends(get_db)):
    game = db.get(Game, game_id)
    if not game:
        raise HTTPException(404, "Game not found")
    latest = db.scalar(
        select(GameSnapshot)
        .where(GameSnapshot.game_id == game_id)
        .order_by(desc(GameSnapshot.collected_at))
        .limit(1)
    )
    return {
        "game": GameOut.model_validate(game),
        "latest_snapshot": snapshot_dict(latest),
    }


@router.get("/api/games/{game_id}/snapshots")
def get_snapshots(
    game_id: int,
    limit: int = Query(default=500, ge=1, le=5000),
    db: Session = Depends(get_db),
):
    if not db.get(Game, game_id):
        raise HTTPException(404, "Game not found")
    rows = db.scalars(
        select(GameSnapshot)
        .where(GameSnapshot.game_id == game_id)
        .order_by(desc(GameSnapshot.collected_at))
        .limit(limit)
    ).all()
    return [snapshot_dict(row) for row in reversed(rows)]


@router.post("/api/games/{game_id}/refresh")
async def refresh(game_id: int, db: Session = Depends(get_db)):
    game = db.get(Game, game_id)
    if not game:
        raise HTTPException(404, "Game not found")
    ok = await refresh_game(game, db)
    return {
        "success": ok,
        "message": "Updated" if ok else "No verified data returned by this collector.",
    }


@router.post("/api/games/{game_id}/watch")
def toggle_watch(game_id: int, db: Session = Depends(get_db)):
    game = db.get(Game, game_id)
    if not game:
        raise HTTPException(404, "Game not found")
    game.is_watched = not game.is_watched
    db.commit()
    return {"is_watched": game.is_watched}


@router.get("/api/watchlists", response_model=list[WatchlistOut])
def list_watchlists(db: Session = Depends(get_db)):
    return db.scalars(select(Watchlist).order_by(Watchlist.name)).all()


@router.post("/api/watchlists", response_model=WatchlistOut)
def create_watchlist(payload: WatchlistCreate, db: Session = Depends(get_db)):
    existing = db.scalar(select(Watchlist).where(Watchlist.name == payload.name))
    if existing:
        raise HTTPException(409, "Watchlist already exists.")
    item = Watchlist(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.post("/api/watchlists/{watchlist_id}/games/{game_id}")
def add_to_watchlist(watchlist_id: int, game_id: int, db: Session = Depends(get_db)):
    if not db.get(Watchlist, watchlist_id) or not db.get(Game, game_id):
        raise HTTPException(404, "Watchlist or game not found")
    existing = db.scalar(
        select(WatchlistGame).where(
            WatchlistGame.watchlist_id == watchlist_id,
            WatchlistGame.game_id == game_id,
        )
    )
    if not existing:
        db.add(WatchlistGame(watchlist_id=watchlist_id, game_id=game_id))
        db.commit()
    return {"success": True}


@router.get("/api/collectors/status")
def collector_status(db: Session = Depends(get_db)):
    runs = db.scalars(
        select(CollectorRun).order_by(desc(CollectorRun.started_at)).limit(20)
    ).all()
    return runs


@router.post("/api/collectors/run")
async def run_collectors(
    platform: str | None = Query(default=None, pattern="^(roblox|fortnite)$"),
    db: Session = Depends(get_db),
):
    targets = [platform] if platform else ["roblox", "fortnite"]
    results = []
    for target in targets:
        results.append(await run_platform_collection(target, db))
    return {"results": results}


def create_app(
    database_engine: Engine | None = None,
    *,
    create_tables: bool = False,
    enable_scheduler: bool = True,
) -> FastAPI:
    """Build an API instance with isolated storage and explicit lifecycle side effects.

    Schema creation is opt-in for tests/development only. Normal application startup
    expects the database to have been upgraded with Alembic before the app starts.
    """
    selected_engine = database_engine if database_engine is not None else default_engine
    session_factory = session_factory_for(selected_engine)

    def get_app_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if create_tables:
            # Explicit opt-in for isolated test databases; production schema changes
            # must be applied through `alembic upgrade head`.
            ensure_sqlite_parent(selected_engine)
            Base.metadata.create_all(bind=selected_engine)
        if enable_scheduler:
            start_scheduler(session_factory)
        try:
            yield
        finally:
            if enable_scheduler:
                stop_scheduler()

    application = FastAPI(title="TrendScope API", version="0.1.0", lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.dependency_overrides[get_db] = get_app_db
    application.include_router(router)
    return application


app = create_app()
