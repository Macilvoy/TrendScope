from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

class Settings(BaseSettings):
    app_name: str = "TrendScope"
    app_env: str = "development"
    database_url: str = "sqlite:///data/database/trendscope.db"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    collection_enabled: bool = True
    collection_interval_minutes: int = 60
    roblox_discovery_enabled: bool = True
    fortnite_discovery_enabled: bool = True
    roblox_request_timeout: int = 20
    fortnite_request_timeout: int = 20
    roblox_user_agent: str = "TrendScope/0.1 (local analytics project)"
    roblox_discovery_queries: str = "simulator,tycoon,obby,anime,battlegrounds,horror,survival,incremental,tower defense,roleplay"
    fortnite_api_key: str = ""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]

settings = Settings()
