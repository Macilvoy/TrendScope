import asyncio
from datetime import datetime, timezone
import json

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.collectors.base import NormalizedGame
from app.collectors import service
from app.database import Base
from app.domain.data_contract import CollectionFailure, FailureScope
from app.models import CollectorRun, Game, GameSnapshot
from app.observations.models import CollectionOutcomeRecord, ObservationRecord
from app.observations.repository import ObservationRepository


@pytest.fixture
def database_session(tmp_path):
    database_path = tmp_path / "collector-pipeline.sqlite3"
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        with session_factory() as db:
            yield db
    finally:
        engine.dispose()


def bind_observation_repository(monkeypatch, db):
    """Keep observation persistence on the same isolated DB as this test."""
    factory = sessionmaker(bind=db.get_bind(), expire_on_commit=False)
    monkeypatch.setattr(
        service,
        "_observation_repository",
        ObservationRepository(factory),
    )
    return factory


def make_game(platform, external_id, metrics, **overrides):
    fields = {
        "platform": platform,
        "external_id": external_id,
        "name": f"{platform} title",
        "metrics": metrics,
        "raw": {"provider": platform, "external_id": external_id},
        "discovery_source": f"{platform}_source",
        "expected_metric_keys": tuple(metrics),
    }
    return NormalizedGame(**(fields | overrides))


def test_upsert_projects_roblox_observations_without_changing_snapshot_data(database_session):
    item = make_game(
        "roblox",
        "R-1",
        {
            "ccu": 0,
            "visits": 20,
            "favorites": None,
            "likes": 4,
            "dislikes": 1,
        },
        expected_metric_keys=("ccu", "visits", "favorites", "likes", "dislikes"),
    )

    game, created = service._upsert_game(database_session, item, "run-1")
    database_session.commit()

    snapshot = database_session.scalar(
        select(GameSnapshot).where(GameSnapshot.game_id == game.id)
    )
    assert created is True
    assert snapshot.ccu == 0
    assert snapshot.visits == 20
    assert snapshot.favorites is None
    assert snapshot.likes == 4
    assert snapshot.dislikes == 1
    assert snapshot.source == "roblox_source"
    assert snapshot.raw_json == json.dumps(item.raw)
    assert (snapshot.collected_at.minute, snapshot.collected_at.second, snapshot.collected_at.microsecond) == (0, 0, 0)


def test_upsert_projects_fortnite_recommendations_to_legacy_likes_column(database_session):
    item = make_game(
        "fortnite",
        "F-1",
        {
            "peak_ccu": 8,
            "minutes_played": 30.5,
            "minutes_per_player": 3.5,
            "plays": 90,
            "favorites": 7,
            "unique_players": 40,
            "likes": 5,
        },
    )

    game, _ = service._upsert_game(database_session, item, "run-2")
    database_session.commit()

    snapshot = database_session.scalar(
        select(GameSnapshot).where(GameSnapshot.game_id == game.id)
    )
    assert snapshot.peak_ccu == 8
    assert snapshot.minutes_played == 30.5
    assert snapshot.minutes_per_player == 3.5
    assert snapshot.plays == 90
    assert snapshot.favorites == 7
    assert snapshot.unique_players == 40
    assert snapshot.likes == 5


def test_same_hour_snapshot_remains_unchanged(monkeypatch, database_session):
    fixed_now = datetime(2026, 11, 27, 12, 30, tzinfo=timezone.utc)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now if tz is None else fixed_now.astimezone(tz)

    monkeypatch.setattr(service, "datetime", FrozenDateTime)
    first = make_game("roblox", "R-2", {"ccu": 10})
    second = make_game("roblox", "R-2", {"ccu": 99}, name="Updated title")

    game, _ = service._upsert_game(database_session, first, "run-3")
    service._upsert_game(database_session, second, "run-4")
    database_session.commit()

    snapshots = database_session.scalars(
        select(GameSnapshot).where(GameSnapshot.game_id == game.id)
    ).all()
    assert len(snapshots) == 1
    assert snapshots[0].ccu == 10


def test_scheduled_collection_persists_partial_status_and_failure_details(database_session, monkeypatch):
    class PartialCollector:
        def __init__(self):
            self.failures = [CollectionFailure(
                scope=FailureScope.REQUEST,
                detail="Roblox discovery query failed: offline",
            )]

        async def discover(self):
            return [make_game("roblox", "R-3", {"ccu": 6})]

        async def fetch_game(self, _external_id):
            raise AssertionError("unwatched game must not be refreshed")

        async def close(self):
            pass

    monkeypatch.setattr(service, "RobloxCollector", PartialCollector)

    result = asyncio.run(service.run_platform_collection("roblox", database_session))
    run = database_session.scalar(select(CollectorRun))

    assert result == {
        "platform": "roblox",
        "discovered": 1,
        "new": 1,
        "updated": 0,
        "watched_refreshed": 0,
    }
    assert run.status == "partial"
    assert run.error == "Roblox discovery query failed: offline"
    assert run.finished_at is not None


def test_watched_refresh_exception_is_item_failure_and_partial(database_session, monkeypatch):
    database_session.add(Game(
        platform="roblox",
        external_id="R-watched",
        name="Watched game",
        is_watched=True,
    ))
    database_session.commit()

    class WatchedFailureCollector:
        failures = []

        async def discover(self):
            return [make_game("roblox", "R-4", {"ccu": 2})]

        async def fetch_game(self, external_id):
            raise TimeoutError(f"refresh timeout for {external_id}")

        async def close(self):
            pass

    monkeypatch.setattr(service, "RobloxCollector", WatchedFailureCollector)

    asyncio.run(service.run_platform_collection("roblox", database_session))
    run = database_session.scalar(select(CollectorRun))

    assert run.status == "partial"
    assert "Could not refresh watched roblox game R-watched" in run.error
    assert "refresh timeout for R-watched" in run.error


def test_all_failed_collection_keeps_legacy_error_status_and_response_shape(database_session, monkeypatch):
    class FailedCollector:
        failures = []

        async def discover(self):
            raise TimeoutError("discovery timeout")

        async def close(self):
            pass

    monkeypatch.setattr(service, "RobloxCollector", FailedCollector)

    result = asyncio.run(service.run_platform_collection("roblox", database_session))
    run = database_session.scalar(select(CollectorRun))

    assert set(result) == {"platform", "error"}
    assert result["error"] == "discovery timeout"
    assert run.status == "error"
    assert "roblox collection failed: discovery timeout" in run.error


def test_manual_refresh_keeps_boolean_api_shape_and_logs_subrequest_failures(client, monkeypatch, caplog):
    game = client.post("/api/games", json={
        "platform": "roblox",
        "external_id": "R-manual",
        "name": "Manual refresh game",
    }).json()

    class ManualPartialCollector:
        failures = [CollectionFailure(
            scope=FailureScope.ITEM,
            detail="Roblox votes request failed: timeout",
        )]

        async def fetch_game(self, _external_id):
            return make_game("roblox", "R-manual", {"ccu": 3})

        async def close(self):
            pass

    monkeypatch.setattr(service, "RobloxCollector", ManualPartialCollector)

    response = client.post(f"/api/games/{game['id']}/refresh")

    assert response.status_code == 200
    assert response.json() == {"success": True, "message": "Updated"}
    assert "Roblox votes request failed: timeout" in caplog.text


def test_collector_api_keeps_response_fields_and_surfaces_partial_run(client, monkeypatch):
    class PartialCollector:
        def __init__(self):
            self.failures = [CollectionFailure(
                scope=FailureScope.REQUEST,
                detail="Roblox discovery query failed: offline",
            )]

        async def discover(self):
            return [make_game("roblox", "R-api", {"ccu": 2})]

        async def close(self):
            pass

    monkeypatch.setattr(service, "RobloxCollector", PartialCollector)

    run_response = client.post("/api/collectors/run?platform=roblox")
    status_response = client.get("/api/collectors/status")

    assert run_response.status_code == 200
    assert run_response.json() == {"results": [{
        "platform": "roblox",
        "discovered": 1,
        "new": 1,
        "updated": 0,
        "watched_refreshed": 0,
    }]}
    status = status_response.json()[0]
    assert set(status) == {
        "id",
        "platform",
        "started_at",
        "finished_at",
        "status",
        "discovered_count",
        "updated_count",
        "error",
    }
    assert status["status"] == "partial"
    assert status["error"] == "Roblox discovery query failed: offline"


def test_scheduled_collection_persists_observations_and_partial_outcome(
    database_session, monkeypatch
):
    factory = bind_observation_repository(monkeypatch, database_session)

    class PartialCollector:
        def __init__(self):
            self.failures = [CollectionFailure(
                scope=FailureScope.REQUEST,
                detail="Roblox discovery query failed: offline",
            )]

        async def discover(self):
            return [make_game("roblox", "R-persist", {"ccu": 6, "visits": 42})]

        async def close(self):
            pass

    monkeypatch.setattr(service, "RobloxCollector", PartialCollector)

    result = asyncio.run(service.run_platform_collection("roblox", database_session))

    with factory() as session:
        observations = session.scalars(
            select(ObservationRecord).where(
                ObservationRecord.provider_entity_id == "R-persist"
            )
        ).all()
        outcomes = session.scalars(select(CollectionOutcomeRecord)).all()

    assert result["discovered"] == 1
    assert len(observations) >= 2
    assert {row.metric_key for row in observations} >= {"ccu", "visits"}
    assert len(outcomes) == 1
    assert outcomes[0].status == "partial"
    assert outcomes[0].failures == [{
        "scope": "request",
        "detail": "Roblox discovery query failed: offline",
    }]


def test_all_failed_scheduled_collection_persists_failure_outcome(
    database_session, monkeypatch
):
    factory = bind_observation_repository(monkeypatch, database_session)

    class FailedCollector:
        failures = []

        async def discover(self):
            raise TimeoutError("discovery timeout")

        async def close(self):
            pass

    monkeypatch.setattr(service, "RobloxCollector", FailedCollector)

    result = asyncio.run(service.run_platform_collection("roblox", database_session))

    with factory() as session:
        observations = session.scalars(select(ObservationRecord)).all()
        outcomes = session.scalars(select(CollectionOutcomeRecord)).all()

    assert result["error"] == "discovery timeout"
    assert observations == []
    assert len(outcomes) == 1
    assert outcomes[0].status == "failed"
    assert outcomes[0].failures
