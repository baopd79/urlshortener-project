from datetime import datetime

from pydantic import AnyHttpUrl
from sqlmodel import SQLModel


# ---------- Input ----------

class ShortenRequest(SQLModel):
    url: AnyHttpUrl


# ---------- Output ----------

class ShortenResponse(SQLModel):
    short_code: str
    short_url: str
    original_url: str
    expires_at: datetime | None
    created_at: datetime
