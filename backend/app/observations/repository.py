"""Transactional persistence and historical queries for observation contracts."""

from collections.abc import Iterable
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from ..domain.data_contract import (
    CollectionOutcome,
    Observation,
    ObservationDelivery,
    compare_observation_delivery,
)
from .models import CollectionOutcomeRecord, ObservationRecord


class ObservationConflictError(ValueError):
    """An observation ID was reused for different validated content."""


class CollectionOutcomeConflictError(ValueError):
    """A collection ID was reused for a different outcome."""


def _database_timestamp(value: datetime | None) -> datetime | None:
    """Store UTC as naive datetime for consistent SQLite round-trips."""
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("repository timestamps must be timezone-aware")
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _contract_timestamp(value: datetime | None) -> datetime | None:
    """Restore database timestamps as timezone-aware UTC values."""
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _observation_record(observation: Observation) -> ObservationRecord:
    return ObservationRecord(
        observation_id=observation.observation_id,
        platform=observation.platform,
        provider_entity_id=observation.provider_entity_id,
        metric_key=observation.metric_key,
        unit=observation.unit,
        value_state=observation.value_state.value,
        value=observation.value,
        quality=observation.quality.value if observation.quality is not None else None,
        source=observation.source,
        collection_id=observation.collection_id,
        observed_at=_database_timestamp(observation.observed_at),
        processed_at=_database_timestamp(observation.processed_at),
        source_reference=observation.source_reference,
        raw_payload=observation.raw_payload,
        diagnostic_text=observation.diagnostic_text,
    )


def _observation_contract(record: ObservationRecord) -> Observation:
    return Observation(
        observation_id=record.observation_id,
        platform=record.platform,
        provider_entity_id=record.provider_entity_id,
        metric_key=record.metric_key,
        unit=record.unit,
        value_state=record.value_state,
        value=record.value,
        quality=record.quality,
        source=record.source,
        collection_id=record.collection_id,
        observed_at=_contract_timestamp(record.observed_at),
        processed_at=_contract_timestamp(record.processed_at),
        source_reference=record.source_reference,
        raw_payload=record.raw_payload,
        diagnostic_text=record.diagnostic_text,
    )


def _outcome_record(outcome: CollectionOutcome) -> CollectionOutcomeRecord:
    if outcome.completed_at is None:
        raise ValueError("only finished collection outcomes can be persisted")
    return CollectionOutcomeRecord(
        collection_id=outcome.collection_id,
        platform=outcome.platform,
        source=outcome.source,
        started_at=_database_timestamp(outcome.started_at),
        completed_at=_database_timestamp(outcome.completed_at),
        status=outcome.status.value,
        failures=[failure.model_dump(mode="json") for failure in outcome.failures],
    )


def _outcome_contract(record: CollectionOutcomeRecord) -> CollectionOutcome:
    return CollectionOutcome(
        collection_id=record.collection_id,
        platform=record.platform,
        source=record.source,
        started_at=_contract_timestamp(record.started_at),
        completed_at=_contract_timestamp(record.completed_at),
        status=record.status,
        failures=record.failures or [],
    )


def _event_time_expression():
    """Use source observation time when present, otherwise processing time."""
    return func.coalesce(ObservationRecord.observed_at, ObservationRecord.processed_at)


class ObservationRepository:
    """Persist completed collections and query their immutable history."""

    def __init__(self, session_factory: sessionmaker):
        self._session_factory = session_factory

    def persist_collection(
        self,
        observations: Iterable[Observation],
        outcome: CollectionOutcome,
    ) -> list[ObservationDelivery]:
        """Persist observations and their outcome in one transaction.

        Re-delivery of identical observations is harmless. Reuse of an
        observation or collection ID with different content aborts the
        complete transaction.
        """
        if outcome.completed_at is None:
            raise ValueError("only finished collection outcomes can be persisted")

        items = tuple(observations)
        for item in items:
            if item.collection_id != outcome.collection_id:
                raise ValueError(
                    "all observations must belong to the persisted collection"
                )

        deliveries: list[ObservationDelivery] = []

        with self._session_factory() as session:
            with session.begin():
                # SQLite's legacy transaction mode may not physically begin
                # before a SAVEPOINT. Begin explicitly to keep the batch atomic.
                if session.get_bind().dialect.name == "sqlite":
                    session.connection().exec_driver_sql("BEGIN")

                for item in items:
                    record = _observation_record(item)
                    try:
                        with session.begin_nested():
                            session.add(record)
                            session.flush()
                        deliveries.append(ObservationDelivery.DISTINCT)
                    except IntegrityError:
                        existing_record = session.scalar(
                            select(ObservationRecord).where(
                                ObservationRecord.observation_id == item.observation_id
                            )
                        )
                        if existing_record is None:
                            raise

                        existing = _observation_contract(existing_record)
                        delivery = compare_observation_delivery(existing, item)
                        if delivery is ObservationDelivery.CONFLICT:
                            raise ObservationConflictError(
                                f"observation ID {item.observation_id!r} "
                                "already exists with different content"
                            )
                        deliveries.append(delivery)

                incoming_outcome = _outcome_record(outcome)
                try:
                    with session.begin_nested():
                        session.add(incoming_outcome)
                        session.flush()
                except IntegrityError:
                    existing_record = session.scalar(
                        select(CollectionOutcomeRecord).where(
                            CollectionOutcomeRecord.collection_id == outcome.collection_id
                        )
                    )
                    if existing_record is None:
                        raise

                    existing = _outcome_contract(existing_record)
                    if existing.model_dump(mode="json") != outcome.model_dump(mode="json"):
                        raise CollectionOutcomeConflictError(
                            f"collection ID {outcome.collection_id!r} "
                            "already exists with different content"
                        )

        return deliveries

    def get_history(
        self,
        platform: str,
        provider_entity_id: str,
        metric_key: str,
        *,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        limit: int | None = None,
    ) -> list[Observation]:
        """Return one metric's history in ascending event-time order.

        Event time is ``observed_at`` when supplied by the provider, otherwise
        ``processed_at``. Bounds are inclusive and must be timezone-aware.
        Missing, unavailable, and invalid records are included.
        """
        if limit is not None and limit < 1:
            raise ValueError("limit must be at least 1")
        start_value = _database_timestamp(start_at)
        end_value = _database_timestamp(end_at)
        if start_value is not None and end_value is not None and start_value > end_value:
            raise ValueError("start_at must be less than or equal to end_at")

        event_time = _event_time_expression()
        statement = select(ObservationRecord).where(
            ObservationRecord.platform == platform,
            ObservationRecord.provider_entity_id == provider_entity_id,
            ObservationRecord.metric_key == metric_key,
        )
        if start_value is not None:
            statement = statement.where(event_time >= start_value)
        if end_value is not None:
            statement = statement.where(event_time <= end_value)
        statement = statement.order_by(
            event_time.asc(),
            ObservationRecord.processed_at.asc(),
            ObservationRecord.observation_id.asc(),
        )
        if limit is not None:
            statement = statement.limit(limit)

        with self._session_factory() as session:
            records = session.scalars(statement).all()
        return [_observation_contract(record) for record in records]

    def get_latest(
        self,
        platform: str,
        provider_entity_id: str,
        metric_key: str | None = None,
    ) -> dict[str, Observation]:
        """Return the latest record for each metric (or one requested metric)."""
        event_time = _event_time_expression()
        statement = select(ObservationRecord).where(
            ObservationRecord.platform == platform,
            ObservationRecord.provider_entity_id == provider_entity_id,
        )
        if metric_key is not None:
            statement = statement.where(ObservationRecord.metric_key == metric_key)
        statement = statement.order_by(
            ObservationRecord.metric_key.asc(),
            event_time.desc(),
            ObservationRecord.processed_at.desc(),
            ObservationRecord.observation_id.desc(),
        )

        latest: dict[str, Observation] = {}
        with self._session_factory() as session:
            for record in session.scalars(statement):
                if record.metric_key not in latest:
                    latest[record.metric_key] = _observation_contract(record)
        return latest

    def get_collection_outcome(self, collection_id: str) -> CollectionOutcome | None:
        """Return a collection outcome, or ``None`` when it does not exist."""
        with self._session_factory() as session:
            record = session.get(CollectionOutcomeRecord, collection_id)
            return _outcome_contract(record) if record is not None else None
