import httpx
from .base import BaseCollector, NormalizedGame
from ..config import settings
from ..domain.data_contract import FailureScope


def _items(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("data", "islands", "items"):
            if isinstance(payload.get(key), list):
                return payload[key]
    return []


class FortniteCollector(BaseCollector):
    platform = "fortnite"
    base_url = "https://api.fortnite.com/ecosystem/v1"

    def __init__(self):
        super().__init__()
        self.client = httpx.AsyncClient(
            timeout=settings.fortnite_request_timeout,
            headers={"Accept": "application/json", "User-Agent": "TrendScope/0.1"},
        )

    async def discover(self) -> list[NormalizedGame]:
        # Official public Fortnite Data API. Islands are paginated; first page only
        # during the initial foundation release to keep collection polite.
        response = await self.client.get(f"{self.base_url}/islands", params={"size": 100})
        response.raise_for_status()
        payload = response.json()
        results = []
        for item in _items(payload):
            code = item.get("code") or item.get("islandCode")
            title = item.get("title") or item.get("name")
            if not code or not title:
                continue
            results.append(NormalizedGame(
                platform="fortnite",
                external_id=str(code),
                name=str(title),
                creator_name=item.get("creatorCode") or item.get("creatorName"),
                description=item.get("description"),
                url=f"https://www.fortnite.com/@{item.get('creatorCode')}/{code}" if item.get("creatorCode") else f"https://www.fortnite.com/creative/island-codes/{code}",
                thumbnail_url=item.get("imageUrl") or item.get("image"),
                category=item.get("category"),
                raw=item,
                discovery_source="fortnite_data_api_islands",
                expected_metric_keys=(),
            ))
        return results

    async def fetch_game(self, external_id: str) -> NormalizedGame | None:
        response = await self.client.get(f"{self.base_url}/islands/{external_id}")
        if response.status_code == 404:
            return None
        response.raise_for_status()
        metadata = response.json()
        # The API returns interval-based aggregates, not an always-live CCU value.
        # 24h is a useful baseline snapshot; absent metrics stay null.
        metrics = {}
        metrics_raw = None
        try:
            metrics_response = await self.client.get(f"{self.base_url}/islands/{external_id}/metrics/24h")
            if metrics_response.is_success:
                metrics_raw = metrics_response.json()
                metrics = self._normalize_metrics(metrics_raw)
        except httpx.HTTPError as exc:
            self.record_failure(
                FailureScope.ITEM,
                f"Fortnite 24-hour metrics request for island {external_id} failed: {exc or type(exc).__name__}",
            )
        else:
            if not metrics_response.is_success:
                self.record_failure(
                    FailureScope.ITEM,
                    f"Fortnite 24-hour metrics request for island {external_id} returned HTTP {metrics_response.status_code}",
                )
        code = metadata.get("code", external_id)
        title = metadata.get("title") or metadata.get("displayName") or f"Fortnite island {code}"
        return NormalizedGame(
            platform="fortnite",
            external_id=str(code),
            name=str(title),
            creator_name=metadata.get("creatorCode"),
            description=metadata.get("description"),
            url=f"https://www.fortnite.com/creative/island-codes/{code}",
            thumbnail_url=metadata.get("imageUrl") or metadata.get("image"),
            category=metadata.get("category"),
            metrics=metrics,
            raw={"metadata": metadata, "metrics": metrics_raw},
            discovery_source="fortnite_data_api",
            expected_metric_keys=(
                "peak_ccu",
                "minutes_played",
                "minutes_per_player",
                "plays",
                "favorites",
                "unique_players",
                "likes",
            ),
        )

    @staticmethod
    def _normalize_metrics(payload: dict) -> dict:
        # Metric response shapes are arrays of timestamp/value pairs in the API.
        # Normalize only recognizable fields; do not guess missing values.
        result = {}
        aliases = {
            "peakCCU": "peak_ccu", "peakCcu": "peak_ccu",
            "minutesPlayed": "minutes_played",
            "averageMinutesPerPlayer": "minutes_per_player",
            "plays": "plays", "favorites": "favorites",
            "uniquePlayers": "unique_players",
            "recommendations": "likes",
        }
        for key, target in aliases.items():
            value = payload.get(key)
            if isinstance(value, (int, float)):
                result[target] = value
            elif isinstance(value, list) and value:
                last = value[-1]
                if isinstance(last, dict) and isinstance(last.get("value"), (int, float)):
                    result[target] = last["value"]
        return result

    async def close(self):
        await self.client.aclose()
