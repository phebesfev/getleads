"""add outbound message id to messages

Revision ID: b7c1e4a90d21
Revises: e2d36fe4ec7c
Create Date: 2027-01-01 04:24:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b7c1e4a90d21"
down_revision: str | Sequence[str] | None = "e2d36fe4ec7c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("outbound_message_id", sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "outbound_message_id")
