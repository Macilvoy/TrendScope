from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.domain.data_contract import (
    CollectionFailure,
    CollectionOutcome,
    CollectionStatus,
    FailureScope,
    Observation,
    ObservationDelivery,
    Quality,
    ValueState,
    compare_observation_delivery,
)


UTC = timezone.utc
STARTED_AT = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)
PROCESSED_AT = datetime(2026, 11, 27, 12, 5, tzinfo=UTC)


def make_observation(**overrides):
    fields = {
        "observation_id": "obs-1",
        "platform": "roblox",
        "provider_entity_id": "  RBX:Opaque/ABC  ",
        "metric_key": "concurrent_players",
        "unit": "players",
        "value_state": ValueState.OBSERVED,
        "value": 0,
        "quality": Quality.MEASURED,
        "source": "roblox-public",
        "collection_id": "run-1",
        "observed_at": STARTED_AT,
        "processed_at": PROCESSED_AT,
    }
    return Observation(**(fields | overrides))


def test_observation_requires_context_and_preserves_opaque_provider_id():
    observation = make_observation()

    assert observation.provider_entity_id == "  RBX:Opaque/ABC  "
    for field in (
        "observation_id",
        "platform",
        "provider_entity_id",
        "metric_key",
        "unit",
        "source",
        "collection_id",
        "processed_at",
    ):
        values = observation.model_dump()
        values.pop(field)
        with pytest.raises(ValidationError):
            Observation.model_validate(values)


def test_observation_is_independent_of_database_and_orm_types():
    import app.domain.data_contract as contract

    assert "sqlalchemy" not in contract.__dict__
    assert "Session" not in contract.__dict__
    assert make_observation().value == 0


def test_observation_normalizes_utc_zero_offset_and_rejects_naive_or_non_utc():
    zero_offset = timezone(timedelta(0), name="UTC+00")
    observation = make_observation(
        observed_at=datetime(2026, 11, 27, 13, 0, tzinfo=zero_offset),
        processed_at=datetime(2026, 11, 27, 12, 5, tzinfo=zero_offset),
    )

    assert observation.observed_at == STARTED_AT + timedelta(hours=1)
    assert observation.observed_at.tzinfo is UTC
    with pytest.raises(ValidationError):
        make_observation(processed_at=datetime(2026, 11, 27, 12, 5))
    with pytest.raises(ValidationError):
        make_observation(processed_at=datetime(2026, 11, 27, 13, 5, tzinfo=timezone(timedelta(hours=1))))


@pytest.mark.parametrize("unit", ["unitless", "players", "minutes"])
def test_observation_accepts_explicit_unit_forms(unit):
    assert make_observation(unit=unit).unit == unit


@pytest.mark.parametrize("unit", ["", " players", "players "])
def test_observation_rejects_empty_or_noncanonical_unit_text(unit):
    with pytest.raises(ValidationError):
        make_observation(unit=unit)


def test_observed_value_requires_quality_and_strict_finite_number():
    assert make_observation(value=0, quality=Quality.MEASURED).value == 0
    for value in (None, True, "0", float("nan"), float("inf")):
        with pytest.raises(ValidationError):
            make_observation(value=value)
    with pytest.raises(ValidationError):
        make_observation(quality=None)


@pytest.mark.parametrize(
    ("state", "value", "quality", "diagnostic_text"),
    [
        (ValueState.MISSING, None, None, None),
        (ValueState.UNAVAILABLE, None, None, None),
        (ValueState.INVALID, None, None, "source returned 'unknown'"),
    ],
)
def test_non_observed_states_have_no_numeric_value(state, value, quality, diagnostic_text):
    observation = make_observation(
        value_state=state,
        value=value,
        quality=quality,
        diagnostic_text=diagnostic_text,
        observed_at=None,
    )

    assert observation.value_state is state
    assert observation.value is None
    assert observation.observed_at is None


def test_invalid_numeric_input_is_not_coerced_or_lost():
    with pytest.raises(ValidationError):
        make_observation(value="not-a-number")

    invalid = make_observation(
        value_state=ValueState.INVALID,
        value=None,
        quality=None,
        diagnostic_text="source returned 'not-a-number'",
    )
    assert invalid.value is None
    assert invalid.diagnostic_text == "source returned 'not-a-number'"


def test_optional_source_reference_and_raw_payload_can_be_absent():
    observation = make_observation()

    assert observation.source_reference is None
    assert observation.raw_payload is None


def test_duplicate_classification_uses_id_and_all_validated_fields():
    original = make_observation()

    assert compare_observation_delivery(original, make_observation()) is ObservationDelivery.DUPLICATE
    assert compare_observation_delivery(
        original, make_observation(raw_payload='{"source": "retry"}')
    ) is ObservationDelivery.CONFLICT
    assert compare_observation_delivery(
        original, make_observation(observation_id="obs-2")
    ) is ObservationDelivery.DISTINCT


def test_distinct_ids_remain_distinct_with_same_entity_metric_and_timestamp():
    first = make_observation(observation_id="obs-1")
    second = make_observation(observation_id="obs-2")

    assert first.provider_entity_id == second.provider_entity_id
    assert first.metric_key == second.metric_key
    assert first.observed_at == second.observed_at
    assert compare_observation_delivery(first, second) is ObservationDelivery.DISTINCT


def test_collection_outcome_lifecycle_and_partial_failures():
    running = CollectionOutcome(
        collection_id="run-1",
        platform="roblox",
        source="roblox-public",
        started_at=STARTED_AT,
    )
    partial = running.finish(
        CollectionStatus.PARTIAL,
        PROCESSED_AT,
        (CollectionFailure(scope=FailureScope.ITEM, detail="experience unavailable"),),
    )

    assert running.status is CollectionStatus.RUNNING
    assert running.completed_at is None
    assert partial.status is CollectionStatus.PARTIAL
    assert partial.completed_at == PROCESSED_AT
    assert partial.failures[0].scope is FailureScope.ITEM
    assert partial.started_at == STARTED_AT
    with pytest.raises(ValueError, match="only a running collection"):
        partial.finish(CollectionStatus.SUCCESS, PROCESSED_AT)


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": CollectionStatus.SUCCESS},
        {"status": CollectionStatus.RUNNING, "completed_at": PROCESSED_AT},
        {"status": CollectionStatus.PARTIAL, "completed_at": PROCESSED_AT},
        {"status": CollectionStatus.FAILED, "completed_at": PROCESSED_AT},
        {"status": CollectionStatus.SUCCESS, "completed_at": STARTED_AT - timedelta(seconds=1)},
    ],
)
def test_collection_outcome_rejects_invalid_lifecycle(overrides):
    fields = {
        "collection_id": "run-1",
        "platform": "roblox",
        "source": "roblox-public",
        "started_at": STARTED_AT,
    }
    with pytest.raises(ValidationError):
        CollectionOutcome(**(fields | overrides))


def test_collection_failure_rejects_empty_details():
    with pytest.raises(ValidationError):
        CollectionFailure(scope=FailureScope.REQUEST, detail="  ")
