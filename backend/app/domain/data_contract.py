"""Database-independent contracts for observations and collection outcomes."""

from datetime import datetime, timedelta, timezone
from enum import StrEnum
import json
import math
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, field_validator, model_validator


class Quality(StrEnum):
    MEASURED = "measured"
    ESTIMATED = "estimated"
    DERIVED = "derived"
    AI_GENERATED = "ai_generated"


class ValueState(StrEnum):
    OBSERVED = "observed"
    MISSING = "missing"
    UNAVAILABLE = "unavailable"
    INVALID = "invalid"


class CollectionStatus(StrEnum):
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


class FailureScope(StrEnum):
    REQUEST = "request"
    ITEM = "item"


class ObservationDelivery(StrEnum):
    DISTINCT = "distinct"
    DUPLICATE = "duplicate"
    CONFLICT = "conflict"


NonEmptyString = Annotated[str, Field(min_length=1)]
NumericValue = StrictInt | StrictFloat


def _require_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    if value.utcoffset() != timedelta(0):
        raise ValueError("timestamp must represent a UTC instant")
    return value.astimezone(timezone.utc)


class DomainContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Observation(DomainContract):
    observation_id: NonEmptyString
    platform: NonEmptyString
    provider_entity_id: NonEmptyString
    metric_key: NonEmptyString
    unit: NonEmptyString
    value_state: ValueState
    value: NumericValue | None
    quality: Quality | None = None
    source: NonEmptyString
    collection_id: NonEmptyString
    observed_at: datetime | None = None
    processed_at: datetime
    source_reference: str | None = None
    raw_payload: str | None = None
    diagnostic_text: str | None = None

    @field_validator("observation_id", "platform", "metric_key", "unit", "source", "collection_id")
    @classmethod
    def require_canonical_nonempty_string(cls, value: str) -> str:
        if not value.strip() or value != value.strip():
            raise ValueError("value must be non-empty and have no surrounding whitespace")
        return value

    @field_validator("provider_entity_id")
    @classmethod
    def require_opaque_entity_id(cls, value: str) -> str:
        if value == "":
            raise ValueError("provider_entity_id must not be empty")
        return value

    @field_validator("observed_at", "processed_at")
    @classmethod
    def normalize_timestamp_to_utc(cls, value: datetime | None) -> datetime | None:
        return None if value is None else _require_utc(value)

    @field_validator("value")
    @classmethod
    def require_finite_numeric_value(cls, value: int | float | None) -> int | float | None:
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("numeric value must be finite")
        return value

    @model_validator(mode="after")
    def validate_value_state(self) -> "Observation":
        if self.value_state is ValueState.OBSERVED:
            if self.value is None:
                raise ValueError("observed value state requires a numeric value")
            if self.quality is None:
                raise ValueError("observed value state requires quality")
        elif self.value is not None:
            raise ValueError("non-observed value state must not carry a numeric value")

        if self.diagnostic_text is not None and self.value_state is not ValueState.INVALID:
            raise ValueError("diagnostic_text is only valid for invalid values")
        return self


class CollectionFailure(DomainContract):
    scope: FailureScope
    detail: NonEmptyString

    @field_validator("detail")
    @classmethod
    def require_nonempty_detail(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("failure detail must not be empty")
        return value


class CollectionOutcome(DomainContract):
    collection_id: NonEmptyString
    platform: NonEmptyString
    source: NonEmptyString
    started_at: datetime
    completed_at: datetime | None = None
    status: CollectionStatus = CollectionStatus.RUNNING
    failures: tuple[CollectionFailure, ...] = ()

    @field_validator("collection_id", "platform", "source")
    @classmethod
    def require_canonical_nonempty_string(cls, value: str) -> str:
        if not value.strip() or value != value.strip():
            raise ValueError("value must be non-empty and have no surrounding whitespace")
        return value

    @field_validator("started_at", "completed_at")
    @classmethod
    def normalize_timestamp_to_utc(cls, value: datetime | None) -> datetime | None:
        return None if value is None else _require_utc(value)

    @model_validator(mode="after")
    def validate_lifecycle(self) -> "CollectionOutcome":
        if self.status is CollectionStatus.RUNNING:
            if self.completed_at is not None:
                raise ValueError("running collection must not have completed_at")
            if self.failures:
                raise ValueError("running collection must not have failures")
            return self

        if self.completed_at is None:
            raise ValueError("finished collection must have completed_at")
        if self.completed_at < self.started_at:
            raise ValueError("completed_at must not precede started_at")
        if self.status is CollectionStatus.SUCCESS and self.failures:
            raise ValueError("successful collection must not have failures")
        if self.status in (CollectionStatus.PARTIAL, CollectionStatus.FAILED) and not self.failures:
            raise ValueError("partial or failed collection must retain failure details")
        return self

    def finish(
        self,
        status: CollectionStatus,
        completed_at: datetime,
        failures: tuple[CollectionFailure, ...] = (),
    ) -> "CollectionOutcome":
        if self.status is not CollectionStatus.RUNNING:
            raise ValueError("only a running collection can finish")
        if status is CollectionStatus.RUNNING:
            raise ValueError("finished status must not be running")
        return CollectionOutcome(
            collection_id=self.collection_id,
            platform=self.platform,
            source=self.source,
            started_at=self.started_at,
            completed_at=completed_at,
            status=status,
            failures=failures,
        )


def compare_observation_delivery(existing: Observation, incoming: Observation) -> ObservationDelivery:
    """Classify delivery by opaque observation ID and all validated fields."""
    if existing.observation_id != incoming.observation_id:
        return ObservationDelivery.DISTINCT
    if existing.model_dump(mode="json") == incoming.model_dump(mode="json"):
        return ObservationDelivery.DUPLICATE
    return ObservationDelivery.CONFLICT


def observation_json(observation: Observation) -> str:
    """Serialize a validated observation with canonical UTC timestamp output."""
    return json.dumps(observation.model_dump(mode="json"), separators=(",", ":"), sort_keys=True)
