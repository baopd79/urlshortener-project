"""create clicks table

Revision ID: 7f2c9d8b1a43
Revises: df7e1490a35e
Create Date: 2026-05-13 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '7f2c9d8b1a43'
down_revision: str | None = 'df7e1490a35e'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'clicks',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('url_id', sa.Integer(), nullable=False),
        sa.Column(
            'clicked_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column('ip_address', postgresql.INET(), nullable=True),
        sa.Column('user_agent', sa.Text(), nullable=True),
        sa.Column('referer', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['url_id'], ['urls.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'idx_clicks_url_id_date',
        'clicks',
        ['url_id', sa.text('clicked_at DESC')],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index('idx_clicks_url_id_date', table_name='clicks')
    op.drop_table('clicks')
