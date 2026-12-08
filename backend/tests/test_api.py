def sample_game(**overrides):
    return {
        "platform": "roblox",
        "external_id": "12345",
        "name": "Test experience",
        **overrides,
    }


def test_app_uses_temporary_database_and_reports_verified_health(client, database_path):
    response = client.get("/api/health")

    assert response.status_code == 200
    health = response.json()
    assert health["status"] == "ok"
    assert health["database"] == "connected"
    assert health["collectors"]["fortnite"]["authentication_required"] is False
    assert database_path.exists()


def test_factory_construction_has_no_database_or_scheduler_side_effects(test_database, monkeypatch):
    from app import main

    engine, database_path = test_database
    monkeypatch.setattr(main, "start_scheduler", lambda *_: (_ for _ in ()).throw(AssertionError("scheduler started")))
    monkeypatch.setattr(main, "stop_scheduler", lambda: (_ for _ in ()).throw(AssertionError("scheduler stopped")))

    application = main.create_app(
        database_engine=engine,
        create_tables=True,
        enable_scheduler=True,
    )

    assert application is not None
    assert not database_path.exists()


def test_lifespan_creates_isolated_schema_and_starts_then_stops_scheduler(test_database, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    engine, database_path = test_database
    lifecycle_calls = []
    monkeypatch.setattr(main, "start_scheduler", lambda factory: lifecycle_calls.append(("start", factory)))
    monkeypatch.setattr(main, "stop_scheduler", lambda: lifecycle_calls.append(("stop", None)))
    application = main.create_app(
        database_engine=engine,
        create_tables=True,
        enable_scheduler=True,
    )

    with TestClient(application):
        assert database_path.exists()
        assert [call[0] for call in lifecycle_calls] == ["start"]

    assert [call[0] for call in lifecycle_calls] == ["start", "stop"]


def test_health_reports_fortnite_collector_configuration(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "fortnite_discovery_enabled", False)

    health = client.get("/api/health").json()

    assert health["collectors"]["fortnite"] == {
        "enabled": False,
        "authentication_required": False,
    }


def test_empty_dashboard_and_game_list(client):
    assert client.get("/api/dashboard/summary").json() == {
        "total_games": 0,
        "roblox_games": 0,
        "fortnite_islands": 0,
        "watched_games": 0,
        "latest_games": [],
    }
    assert client.get("/api/games").json() == []


def test_create_list_and_summary_game(client):
    created = client.post("/api/games", json=sample_game())

    assert created.status_code == 200
    game = created.json()
    assert game["name"] == "Test experience"
    assert game["platform"] == "roblox"
    assert client.get("/api/games").json() == [game]
    summary = client.get("/api/dashboard/summary").json()
    assert summary["total_games"] == 1
    assert summary["roblox_games"] == 1


def test_game_search_matches_names_and_partial_external_ids_with_platform_filter(client):
    roblox = client.post("/api/games", json=sample_game(external_id="123456789", name="Name target")).json()
    fortnite = client.post(
        "/api/games",
        json=sample_game(platform="fortnite", external_id="ABCD-EFGH", name="Island listing"),
    ).json()

    assert [game["id"] for game in client.get("/api/games?search=target").json()] == [roblox["id"]]
    assert [game["id"] for game in client.get("/api/games?search=4567").json()] == [roblox["id"]]
    assert [game["id"] for game in client.get("/api/games?search=efgh&platform=fortnite").json()] == [fortnite["id"]]
    assert client.get("/api/games?search=efgh&platform=roblox").json() == []


def test_duplicate_game_returns_conflict(client):
    client.post("/api/games", json=sample_game())

    duplicate = client.post("/api/games", json=sample_game())

    assert duplicate.status_code == 409


def test_invalid_platform_query_and_create_payload_are_rejected(client):
    assert client.get("/api/games?platform=minecraft").status_code == 422
    assert client.post("/api/games", json=sample_game(platform="minecraft")).status_code == 422


def test_missing_game_and_snapshots_return_not_found(client):
    assert client.get("/api/games/999").status_code == 404
    assert client.get("/api/games/999/snapshots").status_code == 404
    assert client.post("/api/games/999/watch").status_code == 404


def test_watch_toggle_persists(client):
    game = client.post("/api/games", json=sample_game()).json()

    assert client.post(f"/api/games/{game['id']}/watch").json() == {"is_watched": True}
    assert client.get("/api/games").json()[0]["is_watched"] is True
