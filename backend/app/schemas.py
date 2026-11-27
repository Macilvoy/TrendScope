from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

class GameCreate(BaseModel):
    platform: str = Field(pattern="^(roblox|fortnite)$")
    external_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=300)
    creator_name: str | None = None
    description: str | None = None
    url: str | None = None
    thumbnail_url: str | None = None
    category: str | None = None

class GameOut(BaseModel):
    id: int
    platform: str
    external_id: str
    name: str
    creator_name: str | None
    description: str | None
    url: str | None
    thumbnail_url: str | None
    category: str | None
    is_watched: bool
    first_seen_at: datetime
    last_seen_at: datetime
    model_config = ConfigDict(from_attributes=True)

class WatchlistCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None

class WatchlistOut(BaseModel):
    id: int
    name: str
    description: str | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
