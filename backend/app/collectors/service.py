import json
import logging
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..models import Game, GameSnapshot, DiscoveryEvent, CollectorRun
from .roblox import RobloxCollector
from .fortnite import FortniteCollector

log = logging.getLogger(__name__)

def _upsert_game(db: Session, item):
    game = db.scalar(select(Game).where(
        Game.platform == item.platform,
        Game.external_id == item.external_id
    ))
    now = datetime.now(timezone.utc)
    created = game is None
    if created:
        game = Game(platform=item.platform, external_id=item.external_id, name=item.name)
        db.add(game)
        db.flush()
    game.name = item.name or game.name
    game.creator_name = item.creator_name
    game.description = item.description
    game.url = item.url
    game.thumbnail_url = item.thumbnail_url
    game.category = item.category
    game.last_seen_at = now
    db.add(DiscoveryEvent(game_id=game.id, source=item.discovery_source))
    metrics = item.metrics or {}
    bucket = now.replace(minute=0, second=0, microsecond=0)
    exists = db.scalar(select(GameSnapshot.id).where(
        GameSnapshot.game_id == game.id,
        GameSnapshot.collected_at == bucket
    ))
    if not exists and metrics:
        db.add(GameSnapshot(
            game_id=game.id,
            collected_at=bucket,
            ccu=metrics.get("ccu"),
            visits=metrics.get("visits"),
            plays=metrics.get("plays"),
            favorites=metrics.get("favorites"),
            likes=metrics.get("likes"),
            dislikes=metrics.get("dislikes"),
            minutes_played=metrics.get("minutes_played"),
            minutes_per_player=metrics.get("minutes_per_player"),
            unique_players=metrics.get("unique_players"),
            peak_ccu=metrics.get("peak_ccu"),
            source=item.discovery_source,
            raw_json=json.dumps(item.raw) if item.raw else None,
        ))
    return game, created

async def run_platform_collection(platform: str, db: Session):
    run = CollectorRun(platform=platform, status="running")
    db.add(run)
    db.commit()
    collector = RobloxCollector() if platform == "roblox" else FortniteCollector()
    try:
        discovered = await collector.discover()
        new_count = 0
        updated_count = 0
        for item in discovered:
            _, created = _upsert_game(db, item)
            new_count += int(created)
            updated_count += int(not created)
        db.commit()

        # Refresh only explicitly watched games on the scheduled pass. This keeps
        # request volume bounded while allowing users to expand coverage manually.
        watched_games = db.scalars(
            select(Game).where(Game.platform == platform, Game.is_watched.is_(True)).limit(100)
        ).all()
        refreshed_count = 0
        for watched_game in watched_games:
            try:
                tracked_item = await collector.fetch_game(watched_game.external_id)
                if tracked_item:
                    _upsert_game(db, tracked_item)
                    refreshed_count += 1
                    db.commit()
            except Exception as refresh_error:
                log.warning("Could not refresh watched %s game %s: %s", platform, watched_game.external_id, refresh_error)
                db.rollback()
        run.status = "success"
        run.discovered_count = new_count
        run.updated_count = updated_count + refreshed_count
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
        return {"platform": platform, "discovered": len(discovered), "new": new_count, "updated": updated_count, "watched_refreshed": refreshed_count}
    except Exception as exc:
        db.rollback()
        run.status = "error"
        run.error = str(exc)[:4000]
        run.finished_at = datetime.now(timezone.utc)
        db.add(run)
        db.commit()
        log.exception("%s collection failed", platform)
        return {"platform": platform, "error": str(exc)}
    finally:
        await collector.close()

async def refresh_game(game: Game, db: Session):
    collector = RobloxCollector() if game.platform == "roblox" else FortniteCollector()
    try:
        item = await collector.fetch_game(game.external_id)
        if item:
            _upsert_game(db, item)
            db.commit()
            return True
        return False
    finally:
        await collector.close()
