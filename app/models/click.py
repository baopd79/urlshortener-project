from datetime import UTC, datetime

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Index, Text
from sqlalchemy import func as sa_func
from sqlalchemy.dialects.postgresql import INET
from sqlmodel import Field, SQLModel


class Click(SQLModel, table=True):
    __tablename__ = "clicks"
    __table_args__ = (
        Index("idx_clicks_url_id_date", "url_id", "clicked_at"),
    )

    id: int | None = Field(
        default=None,
        sa_column=Column(BigInteger, primary_key=True, autoincrement=True),
    )
    url_id: int = Field(
        sa_column=Column(ForeignKey("urls.id"), nullable=False),
    )
    clicked_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(DateTime(timezone=True), server_default=sa_func.now(), nullable=False),
    )
    ip_address: str | None = Field(
        default=None,
        sa_column=Column(INET, nullable=True),
    )
    user_agent: str | None = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    referer: str | None = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
