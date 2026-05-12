from datetime import datetime, timezone

from sqlalchemy import BigInteger, Column, DateTime, Index, Text
from sqlalchemy import func as sa_func
from sqlalchemy import text as sa_text
from sqlmodel import Field, SQLModel


class URL(SQLModel, table=True):
    __tablename__ = "urls"
    __table_args__ = (
        Index(
            "idx_urls_expires_at",
            "expires_at",
            postgresql_where=sa_text("expires_at IS NOT NULL"),
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    short_code: str = Field(unique=True, max_length=50)
    original_url: str = Field(sa_column=Column(Text, nullable=False))
    is_custom: bool = Field(default=False)
    is_active: bool = Field(default=True)
    click_count: int = Field(
        default=0,
        sa_column=Column(BigInteger, nullable=False, server_default="0"),
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), server_default=sa_func.now(), nullable=False),
    )
    expires_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
