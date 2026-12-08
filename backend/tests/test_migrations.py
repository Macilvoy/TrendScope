"""Integration tests for the initial Alembic observation schema migration."""

import os
from pathlib import Path
import subprocess
import sys

from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from app.database import Base
from app import models as _application_models  # noqa: F401
from app.observations.models import ObservationRecord


BACKEND_DIR = Path(__file__).resolve().parents[1]


def _database_url(path: Path) -> str:
    # Four slashes make the SQLite path absolute on Windows and POSIX.
    return f"sqlite:///{path.resolve().as_posix()}"


def _upgrade(database_url: str) -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            "alembic.ini",
            "upgrade",
            "head",
        ],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, (
        f"Alembic upgrade failed.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )


def test_fresh_database_migration_creates_observation_tables(tmp_path):
    database_path = tmp_path / "fresh.db"
    database_url = _database_url(database_path)

    _upgrade(database_url)

    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {"alembic_version", "observations", "collection_outcomes"} <= tables

        observation_columns = {
            column["name"] for column in inspector.get_columns("observations")
        }
        assert {
            "observation_id",
            "platform",
            "provider_entity_id",
            "metric_key",
            "unit",
            "value_state",
            "value",
            "quality",
            "source",
            "collection_id",
            "observed_at",
            "processed_at",
            "source_reference",
            "raw_payload",
            "diagnostic_text",
        } <= observation_columns

        outcome_columns = {
            column["name"] for column in inspector.get_columns("collection_outcomes")
        }
        assert {
            "collection_id",
            "platform",
            "source",
            "started_at",
            "completed_at",
            "status",
            "failures",
        } <= outcome_columns
    finally:
        engine.dispose()


def test_existing_application_schema_and_data_survive_migration(tmp_path):
    database_path = tmp_path / "existing.db"
    database_url = _database_url(database_path)

    engine = create_engine(database_url)
    try:
        # Simulate an application database created before Alembic was introduced.
        Base.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE migration_sentinel (id INTEGER PRIMARY KEY, value TEXT)"
            )
            connection.exec_driver_sql(
                "INSERT INTO migration_sentinel (id, value) VALUES (1, 'preserve-me')"
            )
    finally:
        engine.dispose()

    _upgrade(database_url)

    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {
            "migration_sentinel",
            "games",
            "game_snapshots",
            "observations",
            "collection_outcomes",
            "alembic_version",
        } <= tables

        with engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT value FROM migration_sentinel WHERE id = 1"
            ).scalar_one()
            assert row == "preserve-me"
    finally:
        engine.dispose()


def test_existing_observation_data_survives_migration_and_upgrade_is_repeatable(
    tmp_path,
):
    database_path = tmp_path / "preexisting_observations.db"
    database_url = _database_url(database_path)

    engine = create_engine(database_url)
    try:
        # Simulate tables already created by the application's old create_all path.
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(
                ObservationRecord(
                    observation_id="migration-preserve-observation",
                    platform="roblox",
                    provider_entity_id="12345",
                    metric_key="ccu",
                    unit="players",
                    value_state="observed",
                    value=42,
                    quality="measured",
                    source="migration-test",
                    collection_id="migration-test-collection",
                    observed_at=None,
                    processed_at=__import__("datetime").datetime(2026, 1, 1),
                    source_reference=None,
                    raw_payload=None,
                    diagnostic_text=None,
                )
            )
            session.commit()
    finally:
        engine.dispose()

    _upgrade(database_url)
    _upgrade(database_url)

    engine = create_engine(database_url)
    try:
        with Session(engine) as session:
            observation = session.get(
                ObservationRecord, "migration-preserve-observation"
            )
            assert observation is not None
            assert observation.value == 42
            assert observation.collection_id == "migration-test-collection"

        with engine.connect() as connection:
            revision = connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one()
            assert revision == "20261128_01"
    finally:
        engine.dispose()
