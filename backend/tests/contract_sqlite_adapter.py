"""SQLite adapter used only to test domain contract persistence semantics."""

from sqlalchemy import Column, MetaData, String, Table, Text, select
from sqlalchemy.engine import Engine

from app.domain.data_contract import (
    Observation,
    ObservationDelivery,
    compare_observation_delivery,
    observation_json,
)


metadata = MetaData()
observations = Table(
    "contract_test_observations",
    metadata,
    Column("observation_id", String, primary_key=True),
    Column("payload", Text, nullable=False),
)


class ObservationIDConflict(ValueError):
    """Raised when an ID is reused for a different validated observation."""


def create_contract_schema(engine: Engine) -> None:
    metadata.create_all(engine)


def deliver_observation(engine: Engine, incoming: Observation) -> ObservationDelivery:
    with engine.begin() as connection:
        payload = connection.scalar(
            select(observations.c.payload).where(
                observations.c.observation_id == incoming.observation_id
            )
        )
        if payload is None:
            connection.execute(
                observations.insert().values(
                    observation_id=incoming.observation_id,
                    payload=observation_json(incoming),
                )
            )
            return ObservationDelivery.DISTINCT

        existing = Observation.model_validate_json(payload)
        delivery = compare_observation_delivery(existing, incoming)
        if delivery is ObservationDelivery.CONFLICT:
            raise ObservationIDConflict("observation_id already has different content")
        return delivery


def read_observation(engine: Engine, observation_id: str) -> Observation | None:
    with engine.connect() as connection:
        payload = connection.scalar(
            select(observations.c.payload).where(
                observations.c.observation_id == observation_id
            )
        )
    return None if payload is None else Observation.model_validate_json(payload)
