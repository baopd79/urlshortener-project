from datetime import datetime

from pydantic import AnyHttpUrl, BaseModel, ConfigDict


class ShortenRequest(BaseModel):
    url: AnyHttpUrl
    # custom_slug and expires_at added in Phase 5


class ShortenResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    short_code: str
    short_url: str
    original_url: str
    expires_at: datetime | None
    created_at: datetime
