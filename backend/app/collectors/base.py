from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from ..domain.data_contract import CollectionFailure, FailureScope

@dataclass
class NormalizedGame:
    platform: str
    external_id: str
    name: str
    creator_name: str | None = None
    description: str | None = None
    url: str | None = None
    thumbnail_url: str | None = None
    category: str | None = None
    metrics: dict[str, Any] | None = None
    raw: dict[str, Any] | None = None
    discovery_source: str = "manual_or_api"
    expected_metric_keys: tuple[str, ...] = ()

class BaseCollector(ABC):
    platform: str

    def __init__(self):
        self.failures: list[CollectionFailure] = []

    def record_failure(self, scope: FailureScope, detail: str) -> None:
        self.failures.append(CollectionFailure(scope=scope, detail=detail))

    @abstractmethod
    async def discover(self) -> list[NormalizedGame]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_game(self, external_id: str) -> NormalizedGame | None:
        raise NotImplementedError
