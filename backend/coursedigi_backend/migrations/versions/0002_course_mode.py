"""courses.mode: online | in_person | blended (NULL = online)

Revision ID: 0002
Revises: 0001
Create Date: 2026-09-24
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("courses", sa.Column("mode", sa.String(length=16), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch:  # batch: SQLite cannot DROP COLUMN in place everywhere
        batch.drop_column("mode")
