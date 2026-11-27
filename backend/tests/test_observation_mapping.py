from datetime import datetime, timezone

import pytest

from app.collectors.base import NormalizedGame
from app.collectors.observation_mapping import (
    CollectionContext,
    build_collection_outcome,
    map_normalized_game,
)
from app.domain.data_contract import (
    CollectionFailure,
    CollectionStatus,
    FailureScope,
    Quality,
    ValueState,
)


UTC = timezone.utc
STARTED_AT = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)
PROCESSED_AT = datetime(2026, 11, 27, 12, 5, tzinfo=UTC)


def make_context(**overrides):
    fields = {
        "collection_id": "run-1",
        "platform": "roblox",
        "source": "roblox-public",
        "started_at": STARTED_AT,
        "processed_at": PROCESSED_AT,
    }
    return CollectionContext(**(fields | overrides))


def make_game(platform="roblox", **overrides):
    fields = {
        "platform": platform,
        "external_id": "opaque/provider-id",
        "name": "Example",
        "metrics": {},
        "discovery_source": f"{platform}_public_api",
    }
    return NormalizedGame(**(fields | overrides))


def test_maps_roblox_metrics_to_canonical_keys_and_units():
    item = make_game(metrics={
        "ccu": 12,
        "visits": 100,
        "favorites": 9,
        "likes": 8,
        "dislikes": 2,
    })

    observations = map_normalized_game(item, make_context())

    assert [(row.metric_key, row.unit, row.value) for row in observations] == [
        ("ccu", "players", 12),
        ("visits", "count", 100),
        ("favorites", "count", 9),
        ("likes", "count", 8),
        ("dislikes", "count", 2),
    ]


def test_maps_fortnite_metrics_without_conflating_recommendations_and_likes():
    item = make_game(
        platform="fortnite",
        metrics={
            "peak_ccu": 7,
            "minutes_played": 30.5,
            "minutes_per_player": 4.25,
            "plays": 60,
            "favorites": 5,
            "unique_players": 20,
            "likes": 3,
        },
    )
    context = make_context(platform="fortnite", source="fortnite-public")

    observations = map_normalized_game(item, context)

    assert [(row.metric_key, row.unit, row.value) for row in observations] == [
        ("peak_ccu", "players", 7),
        ("minutes_played", "minutes", 30.5),
        ("minutes_per_player", "minutes/player", 4.25),
        ("plays", "count", 60),
        ("favorites", "count", 5),
        ("unique_players", "count", 20),
        ("recommendations", "count", 3),
    ]


def test_observation_ids_are_deterministic_and_collection_scoped():
    item = make_game(metrics={"ccu": 1})
    first = map_normalized_game(item, make_context())[0]
    replay = map_normalized_game(item, make_context())[0]
    next_collection = map_normalized_game(
        item, make_context(collection_id="run-2")
    )[0]

    assert first.observation_id == replay.observation_id
    assert first.model_dump(mode="json") == replay.model_dump(mode="json")
    assert first.observation_id != next_collection.observation_id


def test_expected_absent_and_null_metrics_are_missing_but_unrequested_are_omitted():
    item = make_game(metrics={"favorites": None})

    observations = map_normalized_game(
        item, make_context(), expected_metric_keys=("visits", "favorites")
    )

    assert [(row.metric_key, row.value_state, row.value) for row in observations] == [
        ("visits", ValueState.MISSING, None),
        ("favorites", ValueState.MISSING, None),
    ]
    assert all(row.quality is None for row in observations)
    assert map_normalized_game(
        make_game(metrics={}), make_context()
    ) == []


def test_numeric_zero_is_observed_with_measurement_quality():
    observation = map_normalized_game(
        make_game(metrics={"ccu": 0}), make_context()
    )[0]

    assert observation.value_state is ValueState.OBSERVED
    assert observation.value == 0
    assert observation.quality is Quality.MEASURED


@pytest.mark.parametrize("invalid_value", ["unknown", True, float("nan"), float("inf")])
def test_non_numeric_or_non_finite_metric_values_are_invalid(invalid_value):
    observation = map_normalized_game(
        make_game(metrics={"ccu": invalid_value}), make_context()
    )[0]

    assert observation.value_state is ValueState.INVALID
    assert observation.value is None
    assert observation.quality is None
    assert observation.diagnostic_text


def test_mapping_preserves_provenance_and_does_not_invent_observation_time():
    observation = map_normalized_game(
        make_game(metrics={"ccu": 5}), make_context()
    )[0]

    assert observation.provider_entity_id == "opaque/provider-id"
    assert observation.source == "roblox_public_api"
    assert observation.collection_id == "run-1"
    assert observation.processed_at == PROCESSED_AT
    assert observation.observed_at is None
    assert observation.raw_payload is None


def test_mapping_rejects_platform_mismatch_and_unknown_expected_metric():
    with pytest.raises(ValueError, match="must match"):
        map_normalized_game(
            make_game(platform="fortnite"), make_context(platform="roblox")
        )
    with pytest.raises(ValueError, match="unsupported expected metric"):
        map_normalized_game(
            make_game(), make_context(), expected_metric_keys=("not_a_metric",)
        )


def test_collection_outcome_is_success_without_failures():
    outcome = build_collection_outcome(
        make_context(), completed_at=PROCESSED_AT, successful_item_count=0
    )

    assert outcome.status is CollectionStatus.SUCCESS
    assert outcome.started_at == STARTED_AT
    assert outcome.completed_at == PROCESSED_AT
    assert outcome.failures == ()


def test_collection_outcome_is_partial_and_retains_request_and_item_failures():
    failures = (
        CollectionFailure(scope=FailureScope.REQUEST, detail="search request timed out"),
        CollectionFailure(scope=FailureScope.ITEM, detail="game metrics unavailable"),
    )

    outcome = build_collection_outcome(
        make_context(),
        completed_at=PROCESSED_AT,
        successful_item_count=1,
        failures=failures,
    )

    assert outcome.status is CollectionStatus.PARTIAL
    assert outcome.failures == failures
    assert tuple(failure.scope for failure in outcome.failures) == (
        FailureScope.REQUEST,
        FailureScope.ITEM,
    )


def test_collection_outcome_is_failed_when_all_items_fail():
    failure = CollectionFailure(scope=FailureScope.REQUEST, detail="provider unavailable")

    outcome = build_collection_outcome(
        make_context(),
        completed_at=PROCESSED_AT,
        successful_item_count=0,
        failures=(failure,),
    )

    assert outcome.status is CollectionStatus.FAILED
    assert outcome.failures == (failure,)


@pytest.mark.parametrize("count", [-1, True, 1.5])
def test_collection_outcome_rejects_invalid_successful_item_count(count):
    with pytest.raises(ValueError, match="non-negative integer"):
        build_collection_outcome(
            make_context(), completed_at=PROCESSED_AT, successful_item_count=count
        )
