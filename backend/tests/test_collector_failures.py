import asyncio

import httpx

from app.collectors.fortnite import FortniteCollector
from app.collectors.roblox import RobloxCollector
from app.config import settings
from app.domain.data_contract import FailureScope


def make_response(status_code, json_body=None, url="https://provider.test/resource"):
    request = httpx.Request("GET", url)
    return httpx.Response(status_code, json=json_body, request=request)


class StubClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    async def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    async def aclose(self):
        pass


def test_roblox_discovery_retains_failed_query_and_continues(monkeypatch):
    monkeypatch.setattr(settings, "roblox_discovery_queries", "broken,working")

    async def exercise():
        collector = RobloxCollector()
        await collector.close()
        client = StubClient([
            httpx.ConnectError("offline"),
            make_response(200, {"data": []}),
        ])
        collector.client = client
        try:
            items = await collector.discover()
        finally:
            await collector.close()
        return collector, client, items

    collector, client, items = asyncio.run(exercise())

    assert items == []
    assert len(client.calls) == 2
    assert len(collector.failures) == 1
    assert collector.failures[0].scope is FailureScope.REQUEST
    assert "broken" in collector.failures[0].detail
    assert "offline" in collector.failures[0].detail


def test_roblox_game_fetch_retains_swallowed_subrequest_failures():
    async def exercise():
        collector = RobloxCollector()
        await collector.close()
        collector.client = StubClient([
            make_response(200, {"data": [{
                "id": "R-1",
                "name": "Game",
                "playing": 0,
                "visits": 3,
                "favoritedCount": 5,
            }]}),
            make_response(503),
            httpx.ReadTimeout("votes timeout"),
        ])
        try:
            item = await collector.fetch_game("R-1")
        finally:
            await collector.close()
        return collector, item

    collector, item = asyncio.run(exercise())

    assert item is not None
    assert item.metrics["ccu"] == 0
    assert item.metrics["favorites"] == 5
    assert item.expected_metric_keys == ("ccu", "visits", "favorites", "likes", "dislikes")
    assert len(collector.failures) == 2
    assert all(failure.scope is FailureScope.ITEM for failure in collector.failures)
    assert "HTTP 503" in collector.failures[0].detail
    assert "votes timeout" in collector.failures[1].detail


def test_fortnite_metrics_http_failure_is_retained_and_expected_keys_remain_known():
    async def exercise():
        collector = FortniteCollector()
        await collector.close()
        collector.client = StubClient([
            make_response(200, {"code": "F-1", "title": "Island"}),
            make_response(502),
        ])
        try:
            item = await collector.fetch_game("F-1")
        finally:
            await collector.close()
        return collector, item

    collector, item = asyncio.run(exercise())

    assert item is not None
    assert item.metrics == {}
    assert item.expected_metric_keys == (
        "peak_ccu",
        "minutes_played",
        "minutes_per_player",
        "plays",
        "favorites",
        "unique_players",
        "likes",
    )
    assert len(collector.failures) == 1
    assert collector.failures[0].scope is FailureScope.ITEM
    assert "HTTP 502" in collector.failures[0].detail
