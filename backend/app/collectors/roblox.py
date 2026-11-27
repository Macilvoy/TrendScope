import httpx
from .base import BaseCollector, NormalizedGame
from ..config import settings
from ..domain.data_contract import FailureScope


def _walk_dicts(value):
    """Yield nested dictionaries from inconsistent public search responses."""
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_dicts(child)


class RobloxCollector(BaseCollector):
    platform = "roblox"
    games_url = "https://games.roblox.com/v1/games"
    search_url = "https://apis.roblox.com/search-api/omni-search"

    def __init__(self):
        super().__init__()
        self.client = httpx.AsyncClient(
            timeout=settings.roblox_request_timeout,
            headers={"User-Agent": settings.roblox_user_agent, "Accept": "application/json"},
        )

    async def discover(self) -> list[NormalizedGame]:
        # Roblox's omni-search is public but not a stable, fully documented contract.
        # Use conservative keyword discovery and tolerate schema changes.
        found: dict[str, NormalizedGame] = {}
        queries = [q.strip() for q in settings.roblox_discovery_queries.split(",") if q.strip()]
        for query in queries[:12]:
            try:
                response = await self.client.get(
                    self.search_url,
                    params={"searchQuery": query, "pageType": "Games", "sessionId": "trendscope-local"},
                )
                response.raise_for_status()
                payload = response.json()
                for item in _walk_dicts(payload):
                    universe_id = item.get("universeId") or item.get("universe_id")
                    if not universe_id:
                        continue
                    name = item.get("name") or item.get("title")
                    if not name:
                        continue
                    key = str(universe_id)
                    found[key] = NormalizedGame(
                        platform="roblox",
                        external_id=key,
                        name=str(name),
                        creator_name=(item.get("creator") or {}).get("name") if isinstance(item.get("creator"), dict) else item.get("creatorName"),
                        description=item.get("description"),
                        url=f"https://www.roblox.com/games/{item.get('rootPlaceId') or item.get('placeId')}" if (item.get("rootPlaceId") or item.get("placeId")) else None,
                        thumbnail_url=item.get("thumbnailUrl") or item.get("imageUrl"),
                        category=item.get("genre") or item.get("genreName"),
                        metrics={"ccu": item.get("playerCount") or item.get("playing")},
                        raw=item,
                        discovery_source=f"roblox_omni_search:{query}",
                        expected_metric_keys=("ccu",),
                    )
            except httpx.HTTPError as exc:
                # One failed keyword must not stop other discovery queries.
                self.record_failure(
                    FailureScope.REQUEST,
                    f"Roblox discovery query '{query}' failed: {exc or type(exc).__name__}",
                )
                continue
        return list(found.values())

    async def fetch_game(self, external_id: str) -> NormalizedGame | None:
        response = await self.client.get(self.games_url, params={"universeIds": external_id})
        response.raise_for_status()
        payload = response.json()
        rows = payload.get("data", [])
        if not rows:
            return None
        item = rows[0]
        universe_id = str(item.get("id", external_id))
        favorites = None
        likes = None
        try:
            fav_response = await self.client.get(f"{self.games_url}/{universe_id}/favorites/count")
            if fav_response.is_success:
                favorites = (fav_response.json() or {}).get("favoritesCount")
        except httpx.HTTPError as exc:
            self.record_failure(
                FailureScope.ITEM,
                f"Roblox favorites request for universe {universe_id} failed: {exc or type(exc).__name__}",
            )
        else:
            if not fav_response.is_success:
                self.record_failure(
                    FailureScope.ITEM,
                    f"Roblox favorites request for universe {universe_id} returned HTTP {fav_response.status_code}",
                )
        try:
            votes_response = await self.client.get("https://games.roblox.com/v1/games/votes", params={"universeIds": universe_id})
            if votes_response.is_success:
                vote_rows = votes_response.json().get("data", [])
                if vote_rows:
                    likes = vote_rows[0].get("upVotes")
                    dislikes = vote_rows[0].get("downVotes")
                else:
                    dislikes = None
            else:
                dislikes = None
        except httpx.HTTPError as exc:
            dislikes = None
            self.record_failure(
                FailureScope.ITEM,
                f"Roblox votes request for universe {universe_id} failed: {exc or type(exc).__name__}",
            )
        else:
            if not votes_response.is_success:
                self.record_failure(
                    FailureScope.ITEM,
                    f"Roblox votes request for universe {universe_id} returned HTTP {votes_response.status_code}",
                )
        return NormalizedGame(
            platform="roblox",
            external_id=universe_id,
            name=item.get("name") or f"Roblox universe {external_id}",
            creator_name=(item.get("creator") or {}).get("name"),
            description=item.get("description"),
            url=f"https://www.roblox.com/games/{item.get('rootPlaceId')}" if item.get("rootPlaceId") else None,
            category=item.get("genre"),
            metrics={
                "ccu": item.get("playing"),
                "visits": item.get("visits"),
                "favorites": favorites if favorites is not None else item.get("favoritedCount"),
                "likes": likes,
                "dislikes": dislikes,
            },
            raw=item,
            discovery_source="roblox_games_api",
            expected_metric_keys=("ccu", "visits", "favorites", "likes", "dislikes"),
        )

    async def close(self):
        await self.client.aclose()
