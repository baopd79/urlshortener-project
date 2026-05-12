"""create urls table

Revision ID: a1b2c3d4e5f0
Revises:
Create Date: 2026-05-12 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e5f0"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "urls",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("short_code", sa.String(50), nullable=False),
        sa.Column("original_url", sa.Text, nullable=False),
        sa.Column("is_custom", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("click_count", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("short_code", name="uq_urls_short_code"),
    )
    op.create_index("idx_urls_short_code", "urls", ["short_code"])
    op.create_index(
        "idx_urls_expires_at",
        "urls",
        ["expires_at"],
        postgresql_where=sa.text("expires_at IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("idx_urls_expires_at", table_name="urls")
    op.drop_index("idx_urls_short_code", table_name="urls")
    op.drop_table("urls")
