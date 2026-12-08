"""SQLAlchemy models for immutable metric observations and collection outcomes."""

from datetime import datetime

from sqlalchemy import DateTime, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class ObservationRecord(Base):
    __tablename__ = "observations"

    observation_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    platform: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_entity_id: Mapped[str] = mapped_column(Text, nullable=False)
    metric_key: Mapped[str] = mapped_column(String(128), nullable=False)
    unit: Mapped[str] = mapped_column(String(64), nullable=False)

    value_state: Mapped[str] = mapped_column(String(32), nullable=False)
    # JSON preserves integer values exactly, including values beyond float precision.
    value: Mapped[int | float | None] = mapped_column(JSON, nullable=True)
    quality: Mapped[str | None] = mapped_column(String(32), nullable=True)

    source: Mapped[str] = mapped_column(String(128), nullable=False)
    collection_id: Mapped[str] = mapped_column(String(255), nullable=False)

    # Repository code stores UTC-naive values and restores aware UTC on reads.
    observed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    processed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    source_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    diagnostic_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index(
            "ix_observations_entity_metric_time",
            "platform",
            "provider_entity_id",
            "metric_key",
            "observed_at",
        ),
        Index("ix_observations_collection_id", "collection_id"),
        Index("ix_observations_processed_at", "processed_at"),
    )


class CollectionOutcomeRecord(Base):
    __tablename__ = "collection_outcomes"

    collection_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    platform: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(String(128), nullable=False)

    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    status: Mapped[str] = mapped_column(String(32), nullable=False)
    failures: Mapped[list[dict[str, str]]] = mapped_column(
        JSON, nullable=False, default=list
    )
