from datetime import timezone

import pytest
from sqlalchemy import inspect, select

from app.domain.data_contract import Observation, ObservationDelivery, Quality, ValueState
from app.models import Base
from contract_sqlite_adapter import (
    ObservationIDConflict,
    create_contract_schema,
    deliver_observation,
    metadata as contract_metadata,
    observations,
    read_observation,
)
from test_data_contract import PROCESSED_AT, STARTED_AT, make_observation


def test_test_adapter_uses_temporary_sqlite_and_separate_metadata(test_database):
    engine, database_path = test_database
    production_tables_before = set(Base.metadata.tables)

    create_contract_schema(engine)

    assert database_path.exists()
    assert contract_metadata is not Base.metadata
    assert "contract_test_observations" not in Base.metadata.tables
    assert set(Base.metadata.tables) == production_tables_before
    assert inspect(engine).get_table_names() == ["contract_test_observations"]


def test_test_adapter_round_trips_utc_instants_and_optional_fields(test_database):
    engine, _ = test_database
    create_contract_schema(engine)
    observation = make_observation(source_reference=None, raw_payload=None)

    assert deliver_observation(engine, observation) is ObservationDelivery.DISTINCT
    restored = read_observation(engine, observation.observation_id)

    assert restored == observation
    assert restored.observed_at == STARTED_AT
    assert restored.processed_at == PROCESSED_AT
    assert restored.observed_at.tzinfo is timezone.utc
    assert restored.source_reference is None
    assert restored.raw_payload is None


def test_test_adapter_applies_duplicate_and_conflict_rules_without_replacement(test_database):
    engine, _ = test_database
    create_contract_schema(engine)
    original = make_observation()
    changed = make_observation(raw_payload='{"retried": true}')

    assert deliver_observation(engine, original) is ObservationDelivery.DISTINCT
    assert deliver_observation(engine, original) is ObservationDelivery.DUPLICATE
    with pytest.raises(ObservationIDConflict):
        deliver_observation(engine, changed)

    assert read_observation(engine, original.observation_id) == original


def test_test_adapter_persists_distinct_ids_with_same_entity_metric_and_time(test_database):
    engine, _ = test_database
    create_contract_schema(engine)
    first = make_observation(observation_id="obs-1")
    second = make_observation(observation_id="obs-2")

    assert deliver_observation(engine, first) is ObservationDelivery.DISTINCT
    assert deliver_observation(engine, second) is ObservationDelivery.DISTINCT
    with engine.connect() as connection:
        persisted_ids = set(connection.scalars(select(observations.c.observation_id)))

    assert persisted_ids == {"obs-1", "obs-2"}


@pytest.mark.parametrize(
    ("state", "value", "quality", "diagnostic_text"),
    [
        (ValueState.OBSERVED, 0, Quality.MEASURED, None),
        (ValueState.MISSING, None, None, None),
        (ValueState.UNAVAILABLE, None, None, None),
        (ValueState.INVALID, None, None, "invalid provider value"),
    ],
)
def test_test_adapter_round_trips_each_value_state(test_database, state, value, quality, diagnostic_text):
    engine, _ = test_database
    create_contract_schema(engine)
    observation = make_observation(
        value_state=state,
        value=value,
        quality=quality,
        diagnostic_text=diagnostic_text,
        observed_at=None if state is not ValueState.OBSERVED else STARTED_AT,
    )

    deliver_observation(engine, observation)

    restored = read_observation(engine, observation.observation_id)
    assert restored == observation
    assert restored.value_state is state
    assert restored.value == value
