"""Create immutable observation and collection outcome tables.

Revision ID: 20261128_01
Revises:
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261128_01"
down_revision = None
branch_labels = None
depends_on = None


def _columns(bind, table_name: str) -> set[str]:
    return {column["name"] for column in inspect(bind).get_columns(table_name)}


def _ensure_table_columns(bind, table_name: str, required: set[str]) -> None:
    actual = _columns(bind, table_name)
    missing = required - actual
    if missing:
        raise RuntimeError(
            f"Existing table {table_name!r} is missing required columns: "
            f"{', '.join(sorted(missing))}. No schema changes were made."
        )


def _ensure_index(bind, table_name: str, index_name: str, columns: list[str]) -> None:
    indexes = {index["name"] for index in inspect(bind).get_indexes(table_name)}
    if index_name not in indexes:
        op.create_index(index_name, table_name, columns, unique=False)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "observations" not in existing_tables:
        op.create_table(
            "observations",
            sa.Column("observation_id", sa.String(length=255), primary_key=True),
            sa.Column("platform", sa.String(length=64), nullable=False),
            sa.Column("provider_entity_id", sa.Text(), nullable=False),
            sa.Column("metric_key", sa.String(length=128), nullable=False),
            sa.Column("unit", sa.String(length=64), nullable=False),
            sa.Column("value_state", sa.String(length=32), nullable=False),
            sa.Column("value", sa.JSON(), nullable=True),
            sa.Column("quality", sa.String(length=32), nullable=True),
            sa.Column("source", sa.String(length=128), nullable=False),
            sa.Column("collection_id", sa.String(length=255), nullable=False),
            sa.Column("observed_at", sa.DateTime(), nullable=True),
            sa.Column("processed_at", sa.DateTime(), nullable=False),
            sa.Column("source_reference", sa.Text(), nullable=True),
            sa.Column("raw_payload", sa.Text(), nullable=True),
            sa.Column("diagnostic_text", sa.Text(), nullable=True),
        )
    else:
        _ensure_table_columns(
            bind,
            "observations",
            {
                "observation_id", "platform", "provider_entity_id", "metric_key",
                "unit", "value_state", "value", "quality", "source",
                "collection_id", "observed_at", "processed_at",
                "source_reference", "raw_payload", "diagnostic_text",
            },
        )

    _ensure_index(
        bind,
        "observations",
        "ix_observations_entity_metric_time",
        ["platform", "provider_entity_id", "metric_key", "observed_at"],
    )
    _ensure_index(bind, "observations", "ix_observations_collection_id", ["collection_id"])
    _ensure_index(bind, "observations", "ix_observations_processed_at", ["processed_at"])

    # Re-inspect because the table may have been created in this migration.
    existing_tables = set(inspect(bind).get_table_names())
    if "collection_outcomes" not in existing_tables:
        op.create_table(
            "collection_outcomes",
            sa.Column("collection_id", sa.String(length=255), primary_key=True),
            sa.Column("platform", sa.String(length=64), nullable=False),
            sa.Column("source", sa.String(length=128), nullable=False),
            sa.Column("started_at", sa.DateTime(), nullable=False),
            sa.Column("completed_at", sa.DateTime(), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False),
            sa.Column("failures", sa.JSON(), nullable=False),
        )
    else:
        _ensure_table_columns(
            bind,
            "collection_outcomes",
            {
                "collection_id", "platform", "source", "started_at",
                "completed_at", "status", "failures",
            },
        )


def downgrade() -> None:
    # Intentionally non-destructive. These tables may have existed before
    # Alembic was introduced (the app's create_all path can create them).
    # Dropping them here could delete production observation history.
    pass
