import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.main import create_app


@pytest.fixture
def test_database(tmp_path):
    database_path = tmp_path / "isolated-trendscope.sqlite3"
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    try:
        yield engine, database_path
    finally:
        engine.dispose()


@pytest.fixture
def client(test_database):
    engine, _ = test_database
    application = create_app(
        database_engine=engine,
        create_tables=True,
        enable_scheduler=False,
    )
    with TestClient(application) as test_client:
        yield test_client


@pytest.fixture
def database_path(test_database):
    return test_database[1]
