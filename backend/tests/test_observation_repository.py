from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.domain.data_contract import (
    CollectionFailure,
    CollectionOutcome,
    CollectionStatus,
    FailureScope,
    Observation,
    ObservationDelivery,
    Quality,
    ValueState,
)
from app.observations.models import CollectionOutcomeRecord, ObservationRecord
from app.observations.repository import (
    CollectionOutcomeConflictError,
    ObservationConflictError,
    ObservationRepository,
)


@pytest.fixture
def repository(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'observations.db').as_posix()}")
    ObservationRecord.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    yield ObservationRepository(factory), factory
    engine.dispose()


def make_observation(**overrides):
    values = {
        "observation_id": "obs-1",
        "platform": "roblox",
        "provider_entity_id": "opaque-id",
        "metric_key": "visits",
        "unit": "count",
        "value_state": ValueState.OBSERVED,
        "value": 123,
        "quality": Quality.MEASURED,
        "source": "catalog",
        "collection_id": "collection-1",
        "observed_at": None,
        "processed_at": datetime(2026, 11, 28, 0, 0, tzinfo=timezone.utc),
        "source_reference": None,
        "raw_payload": None,
        "diagnostic_text": None,
    }
    values.update(overrides)
    return Observation(**values)


def make_outcome(**overrides):
    values = {
        "collection_id": "collection-1",
        "platform": "roblox",
        "source": "catalog",
        "started_at": datetime(2026, 11, 28, 0, 0, tzinfo=timezone.utc),
        "completed_at": datetime(2026, 11, 28, 0, 1, tzinfo=timezone.utc),
        "status": CollectionStatus.SUCCESS,
        "failures": (),
    }
    values.update(overrides)
    return CollectionOutcome(**values)


def test_persists_observation_and_outcome(repository):
    repo, factory = repository
    result = repo.persist_collection([make_observation()], make_outcome())
    assert result == [ObservationDelivery.DISTINCT]
    with factory() as session:
        saved = session.get(ObservationRecord, "obs-1")
        outcome = session.get(CollectionOutcomeRecord, "collection-1")
    assert saved.value == 123
    assert saved.processed_at == datetime(2026, 11, 28, 0, 0)
    assert outcome.status == "success"


def test_identical_redelivery_is_duplicate(repository):
    repo, _ = repository
    observation = make_observation()
    outcome = make_outcome()
    assert repo.persist_collection([observation], outcome) == [ObservationDelivery.DISTINCT]
    assert repo.persist_collection([observation], outcome) == [ObservationDelivery.DUPLICATE]


def test_conflicting_observation_rolls_back_new_rows(repository):
    repo, factory = repository
    repo.persist_collection([make_observation()], make_outcome())
    second = make_observation(observation_id="obs-2", metric_key="favorites")
    conflicting = make_observation(value=999)
    with pytest.raises(ObservationConflictError):
        repo.persist_collection([second, conflicting], make_outcome())
    with factory() as session:
        ids = session.scalars(select(ObservationRecord.observation_id).order_by(ObservationRecord.observation_id)).all()
    assert ids == ["obs-1"]


def test_preserves_missing_and_invalid_observations(repository):
    repo, factory = repository
    missing = make_observation(observation_id="obs-missing", value_state=ValueState.MISSING, value=None, quality=None)
    invalid = make_observation(observation_id="obs-invalid", value_state=ValueState.INVALID, value=None, quality=None, diagnostic_text="provider returned malformed value")
    repo.persist_collection([missing, invalid], make_outcome())
    with factory() as session:
        missing_saved = session.get(ObservationRecord, "obs-missing")
        invalid_saved = session.get(ObservationRecord, "obs-invalid")
    assert missing_saved.value_state == "missing"
    assert invalid_saved.value_state == "invalid"
    assert invalid_saved.diagnostic_text == "provider returned malformed value"


def test_persists_structured_failures(repository):
    repo, factory = repository
    outcome = make_outcome(status=CollectionStatus.PARTIAL, failures=(CollectionFailure(scope=FailureScope.ITEM, detail="one item failed"),))
    repo.persist_collection([], outcome)
    with factory() as session:
        saved = session.get(CollectionOutcomeRecord, "collection-1")
    assert saved.failures == [{"scope": "item", "detail": "one item failed"}]


def test_rejects_observations_from_another_collection(repository):
    repo, factory = repository
    with pytest.raises(ValueError, match="belong to the persisted collection"):
        repo.persist_collection([make_observation(collection_id="different-collection")], make_outcome())
    with factory() as session:
        assert session.scalar(select(ObservationRecord)) is None


def test_get_history_orders_by_event_time_and_preserves_non_observed_states(repository):
    repo, _ = repository
    base = datetime(2026, 11, 27, 0, 0, tzinfo=timezone.utc)
    records = [
        make_observation(observation_id="obs-late", observed_at=base + timedelta(hours=2), processed_at=base + timedelta(hours=3), value=30),
        make_observation(observation_id="obs-early", observed_at=base, processed_at=base + timedelta(hours=4), value=10),
        make_observation(observation_id="obs-missing", observed_at=base + timedelta(hours=1), processed_at=base + timedelta(hours=5), value_state=ValueState.MISSING, value=None, quality=None),
    ]
    repo.persist_collection(records, make_outcome())

    history = repo.get_history("roblox", "opaque-id", "visits")

    assert [item.observation_id for item in history] == ["obs-early", "obs-missing", "obs-late"]
    assert history[0].observed_at == base
    assert history[1].value_state is ValueState.MISSING
    assert history[2].observed_at.tzinfo is not None


def test_get_history_applies_inclusive_time_bounds_and_limit(repository):
    repo, _ = repository
    base = datetime(2026, 11, 27, tzinfo=timezone.utc)
    records = [
        make_observation(observation_id=f"obs-{hour}", observed_at=base + timedelta(hours=hour), value=hour)
        for hour in range(4)
    ]
    repo.persist_collection(records, make_outcome())

    history = repo.get_history(
        "roblox", "opaque-id", "visits",
        start_at=base + timedelta(hours=1),
        end_at=base + timedelta(hours=3),
        limit=2,
    )
    assert [item.value for item in history] == [1, 2]


def test_get_latest_returns_latest_per_metric_and_outcome(repository):
    repo, _ = repository
    base = datetime(2026, 11, 27, tzinfo=timezone.utc)
    records = [
        make_observation(observation_id="visits-old", observed_at=base, value=10),
        make_observation(observation_id="visits-new", observed_at=base + timedelta(hours=1), value=20),
        make_observation(observation_id="favorites-new", metric_key="favorites", observed_at=base + timedelta(hours=2), value=5),
    ]
    repo.persist_collection(records, make_outcome())

    latest = repo.get_latest("roblox", "opaque-id")
    single = repo.get_latest("roblox", "opaque-id", "visits")
    outcome = repo.get_collection_outcome("collection-1")

    assert set(latest) == {"visits", "favorites"}
    assert latest["visits"].value == 20
    assert latest["favorites"].value == 5
    assert single == {"visits": latest["visits"]}
    assert outcome is not None and outcome.collection_id == "collection-1"
    assert repo.get_collection_outcome("not-found") is None


def test_history_rejects_naive_or_invalid_bounds(repository):
    repo, _ = repository
    with pytest.raises(ValueError, match="timezone-aware"):
        repo.get_history("roblox", "opaque-id", "visits", start_at=datetime(2026, 11, 27))
    with pytest.raises(ValueError, match="limit must be at least 1"):
        repo.get_history("roblox", "opaque-id", "visits", limit=0)
