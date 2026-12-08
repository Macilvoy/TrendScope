import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import Game, GameSnapshot, DiscoveryEvent, CollectorRun
from ..domain.data_contract import (
    CollectionFailure,
    CollectionStatus,
    FailureScope,
    ValueState,
)
from ..observations.repository import ObservationRepository
from .roblox import RobloxCollector
from .fortnite import FortniteCollector
from .observation_mapping import (
    CollectionContext,
    build_collection_outcome,
    map_normalized_game,
)

log = logging.getLogger(__name__)

_observation_repository = ObservationRepository(SessionLocal)


def _collection_outcome(
    collection_id: str,
    platform: str,
    source: str,
    started_at: datetime,
    completed_at: datetime,
    successful_item_count: int,
    failures,
):
    context = CollectionContext(
        collection_id=collection_id,
        platform=platform,
        source=source,
        started_at=started_at,
        processed_at=completed_at,
    )
    return build_collection_outcome(
        context,
        completed_at=completed_at,
        successful_item_count=successful_item_count,
        failures=failures,
    )


def _persist_observations(
    collection_id: str,
    observations: list,
    outcome,
) -> None:
    """Persist observation history independently of the collector transaction."""
    try:
        _observation_repository.persist_collection(observations, outcome)
    except Exception:
        log.exception(
            "Could not persist observations for collection %s",
            collection_id,
        )


def _failure_summary(failures) -> str | None:
    details = "\n".join(failure.detail for failure in failures)
    return details[:4000] or None


def _apply_run_outcome(run: CollectorRun, outcome) -> None:
    if outcome.status is CollectionStatus.PARTIAL:
        run.status = "partial"
    elif outcome.status is CollectionStatus.FAILED:
        # Keep the legacy API status for fully failed runs.
        run.status = "error"
    else:
        run.status = "success"
    run.finished_at = outcome.completed_at
    run.error = _failure_summary(outcome.failures)


def _upsert_game(
    db: Session,
    item,
    collection_id: str | None = None,
    collection_started_at: datetime | None = None,
    observations_out: list | None = None,
):
    game = db.scalar(
        select(Game).where(
            Game.platform == item.platform,
            Game.external_id == item.external_id,
        )
    )
    now = datetime.now(timezone.utc)
    created = game is None

    if created:
        game = Game(
            platform=item.platform,
            external_id=item.external_id,
            name=item.name,
        )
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
    context = CollectionContext(
        collection_id=collection_id or f"manual-refresh:{uuid4()}",
        platform=item.platform,
        source=item.discovery_source,
        started_at=collection_started_at or now,
        processed_at=now,
    )

    observations = map_normalized_game(
        item,
        context,
        item.expected_metric_keys,
    )

    if observations_out is not None:
        observations_out.extend(observations)

    snapshot_metrics = {}
    for observation in observations:
        metric_key = observation.metric_key
        if item.platform == "fortnite" and metric_key == "recommendations":
            metric_key = "likes"

        snapshot_metrics[metric_key] = (
            observation.value
            if observation.value_state is ValueState.OBSERVED
            else None
        )

    bucket = now.replace(minute=0, second=0, microsecond=0)
    exists = db.scalar(
        select(GameSnapshot.id).where(
            GameSnapshot.game_id == game.id,
            GameSnapshot.collected_at == bucket,
        )
    )

    if not exists and metrics:
        db.add(
            GameSnapshot(
                game_id=game.id,
                collected_at=bucket,
                ccu=snapshot_metrics.get("ccu"),
                visits=snapshot_metrics.get("visits"),
                plays=snapshot_metrics.get("plays"),
                favorites=snapshot_metrics.get("favorites"),
                likes=snapshot_metrics.get("likes"),
                dislikes=snapshot_metrics.get("dislikes"),
                minutes_played=snapshot_metrics.get("minutes_played"),
                minutes_per_player=snapshot_metrics.get("minutes_per_player"),
                unique_players=snapshot_metrics.get("unique_players"),
                peak_ccu=snapshot_metrics.get("peak_ccu"),
                source=item.discovery_source,
                raw_json=json.dumps(item.raw) if item.raw else None,
            )
        )

    return game, created


async def run_platform_collection(platform: str, db: Session):
    started_at = datetime.now(timezone.utc)
    run = CollectorRun(
        platform=platform,
        status="running",
        started_at=started_at,
    )
    db.add(run)
    db.commit()

    collection_id = f"collector-run:{run.id}"
    collector = RobloxCollector() if platform == "roblox" else FortniteCollector()

    successful_item_count = 0
    item_failures: list[CollectionFailure] = []
    collected_observations = []

    try:
        discovered = await collector.discover()
        new_count = 0
        updated_count = 0

        for item in discovered:
            _, created = _upsert_game(
                db,
                item,
                collection_id=collection_id,
                collection_started_at=run.started_at,
                observations_out=collected_observations,
            )
            new_count += int(created)
            updated_count += int(not created)

        db.commit()
        successful_item_count += len(discovered)

        # Refresh only explicitly watched games on the scheduled pass. This keeps
        # request volume bounded while allowing users to expand coverage manually.
        watched_games = db.scalars(
            select(Game)
            .where(
                Game.platform == platform,
                Game.is_watched.is_(True),
            )
            .limit(100)
        ).all()

        refreshed_count = 0

        for watched_game in watched_games:
            try:
                tracked_item = await collector.fetch_game(watched_game.external_id)

                if tracked_item:
                    _upsert_game(
                        db,
                        tracked_item,
                        collection_id=collection_id,
                        collection_started_at=run.started_at,
                        observations_out=collected_observations,
                    )
                    db.commit()
                    refreshed_count += 1
                    successful_item_count += 1

            except Exception as refresh_error:
                log.warning(
                    "Could not refresh watched %s game %s: %s",
                    platform,
                    watched_game.external_id,
                    refresh_error,
                )
                item_failures.append(
                    CollectionFailure(
                        scope=FailureScope.ITEM,
                        detail=(
                            f"Could not refresh watched {platform} game "
                            f"{watched_game.external_id}: {refresh_error}"
                        ),
                    )
                )
                db.rollback()

        completed_at = datetime.now(timezone.utc)
        outcome = _collection_outcome(
            collection_id=collection_id,
            platform=platform,
            source=f"{platform}_collector",
            started_at=started_at,
            completed_at=completed_at,
            successful_item_count=successful_item_count,
            failures=(*collector.failures, *item_failures),
        )

        _apply_run_outcome(run, outcome)
        run.discovered_count = new_count
        run.updated_count = updated_count + refreshed_count
        db.commit()

        _persist_observations(
            collection_id,
            collected_observations,
            outcome,
        )

        return {
            "platform": platform,
            "discovered": len(discovered),
            "new": new_count,
            "updated": updated_count,
            "watched_refreshed": refreshed_count,
        }

    except Exception as exc:
        db.rollback()

        completed_at = datetime.now(timezone.utc)
        failures = [*collector.failures, *item_failures]
        failures.append(
            CollectionFailure(
                scope=FailureScope.REQUEST,
                detail=f"{platform} collection failed: {exc}",
            )
        )

        outcome = _collection_outcome(
            collection_id=collection_id,
            platform=platform,
            source=f"{platform}_collector",
            started_at=started_at,
            completed_at=completed_at,
            successful_item_count=successful_item_count,
            failures=failures,
        )

        _apply_run_outcome(run, outcome)
        db.add(run)
        db.commit()

        _persist_observations(
            collection_id,
            collected_observations,
            outcome,
        )

        log.exception("%s collection failed", platform)
        return {"platform": platform, "error": str(exc)}

    finally:
        await collector.close()


async def refresh_game(game: Game, db: Session):
    collector = (
        RobloxCollector()
        if game.platform == "roblox"
        else FortniteCollector()
    )
    started_at = datetime.now(timezone.utc)
    collection_id = f"manual-refresh:{uuid4()}"
    collected_observations = []

    try:
        item = await collector.fetch_game(game.external_id)

        if item:
            _upsert_game(
                db,
                item,
                collection_id=collection_id,
                collection_started_at=started_at,
                observations_out=collected_observations,
            )
            db.commit()

        outcome = _collection_outcome(
            collection_id=collection_id,
            platform=game.platform,
            source=f"{game.platform}_collector",
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
            successful_item_count=int(item is not None),
            failures=collector.failures,
        )

        for failure in outcome.failures:
            log.warning(
                "Manual %s refresh: %s",
                game.platform,
                failure.detail,
            )

        _persist_observations(
            collection_id,
            collected_observations,
            outcome,
        )

        return item is not None

    except Exception as exc:
        db.rollback()

        failures = [
            *collector.failures,
            CollectionFailure(
                scope=FailureScope.ITEM,
                detail=(
                    f"Manual {game.platform} refresh for "
                    f"{game.external_id} failed: {exc}"
                ),
            ),
        ]

        outcome = _collection_outcome(
            collection_id=collection_id,
            platform=game.platform,
            source=f"{game.platform}_collector",
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
            successful_item_count=0,
            failures=failures,
        )

        for failure in outcome.failures:
            log.warning(
                "Manual %s refresh: %s",
                game.platform,
                failure.detail,
            )

        _persist_observations(
            collection_id,
            collected_observations,
            outcome,
        )

        raise

    finally:
        await collector.close()
