"""Map normalized collector results to database-independent data contracts."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
import json
import math
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from ..domain.data_contract import (
    CollectionFailure,
    CollectionOutcome,
    CollectionStatus,
    Observation,
    Quality,
    ValueState,
)
from .base import NormalizedGame


@dataclass(frozen=True)
class CollectionContext:
    collection_id: str
    platform: str
    source: str
    started_at: datetime
    processed_at: datetime


@dataclass(frozen=True)
class MetricDefinition:
    metric_key: str
    unit: str


PLATFORM_METRICS: dict[str, dict[str, MetricDefinition]] = {
    "roblox": {
        "ccu": MetricDefinition("ccu", "players"),
        "visits": MetricDefinition("visits", "count"),
        "favorites": MetricDefinition("favorites", "count"),
        "likes": MetricDefinition("likes", "count"),
        "dislikes": MetricDefinition("dislikes", "count"),
    },
    "fortnite": {
        "peak_ccu": MetricDefinition("peak_ccu", "players"),
        "minutes_played": MetricDefinition("minutes_played", "minutes"),
        "minutes_per_player": MetricDefinition("minutes_per_player", "minutes/player"),
        "plays": MetricDefinition("plays", "count"),
        "favorites": MetricDefinition("favorites", "count"),
        "unique_players": MetricDefinition("unique_players", "count"),
        # FortniteCollector normalizes provider "recommendations" to "likes".
        "likes": MetricDefinition("recommendations", "count"),
    },
}

_OBSERVATION_NAMESPACE = uuid5(NAMESPACE_URL, "urn:trendscope:observation:v1")


def _observation_id(
    collection_id: str,
    platform: str,
    provider_entity_id: str,
    metric_key: str,
) -> str:
    identity = json.dumps(
        [collection_id, platform, provider_entity_id, metric_key],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return str(uuid5(_OBSERVATION_NAMESPACE, identity))


def _is_finite_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return not isinstance(value, float) or math.isfinite(value)


def map_normalized_game(
    item: NormalizedGame,
    context: CollectionContext,
    expected_metric_keys: Iterable[str] = (),
) -> list[Observation]:
    """Map recognized returned and expected metrics for one normalized game."""
    if item.platform != context.platform:
        raise ValueError("collection platform must match normalized game platform")
    if item.platform not in PLATFORM_METRICS:
        raise ValueError(f"unsupported collector platform: {item.platform}")

    definitions = PLATFORM_METRICS[item.platform]
    if isinstance(expected_metric_keys, str):
        raise ValueError("expected_metric_keys must be an iterable of metric keys")
    expected_values = tuple(expected_metric_keys)
    if any(not isinstance(key, str) for key in expected_values):
        raise ValueError("expected metric keys must be strings")
    expected = set(expected_values)
    unknown_expected = expected - definitions.keys()
    if unknown_expected:
        names = ", ".join(sorted(unknown_expected))
        raise ValueError(f"unsupported expected metric key(s) for {item.platform}: {names}")

    metrics = {} if item.metrics is None else item.metrics
    if not isinstance(metrics, Mapping):
        raise ValueError("normalized game metrics must be a mapping")

    keys_to_map = (set(metrics) & definitions.keys()) | expected
    observations = []
    for source_key, definition in definitions.items():
        if source_key not in keys_to_map:
            continue

        raw_value = metrics.get(source_key)
        diagnostic_text = None
        quality = None
        if raw_value is None:
            value_state = ValueState.MISSING
            value = None
        elif _is_finite_number(raw_value):
            value_state = ValueState.OBSERVED
            value = raw_value
            quality = Quality.MEASURED
        else:
            value_state = ValueState.INVALID
            value = None
            diagnostic_text = (
                "metric value must be a finite number; "
                f"received {type(raw_value).__name__}"
            )

        observations.append(Observation(
            observation_id=_observation_id(
                context.collection_id,
                item.platform,
                item.external_id,
                definition.metric_key,
            ),
            platform=item.platform,
            provider_entity_id=item.external_id,
            metric_key=definition.metric_key,
            unit=definition.unit,
            value_state=value_state,
            value=value,
            quality=quality,
            source=item.discovery_source,
            collection_id=context.collection_id,
            observed_at=None,
            processed_at=context.processed_at,
            diagnostic_text=diagnostic_text,
        ))
    return observations


def build_collection_outcome(
    context: CollectionContext,
    completed_at: datetime,
    successful_item_count: int,
    failures: Iterable[CollectionFailure] = (),
) -> CollectionOutcome:
    """Finish a collection outcome from explicit item counts and failures."""
    if isinstance(successful_item_count, bool) or not isinstance(successful_item_count, int):
        raise ValueError("successful_item_count must be a non-negative integer")
    if successful_item_count < 0:
        raise ValueError("successful_item_count must be a non-negative integer")

    failure_details = tuple(failures)
    if not failure_details:
        status = CollectionStatus.SUCCESS
    elif successful_item_count:
        status = CollectionStatus.PARTIAL
    else:
        status = CollectionStatus.FAILED

    running = CollectionOutcome(
        collection_id=context.collection_id,
        platform=context.platform,
        source=context.source,
        started_at=context.started_at,
    )
    return running.finish(status, completed_at, failure_details)
