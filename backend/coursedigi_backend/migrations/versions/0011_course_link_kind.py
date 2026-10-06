"""course links: courses.link_kind + link_hint_en/hi.
Course `link_kind` (course | portal) and `link_hint` (CONTRACT §3). All nullable.

Revision ID: 0011
Revises: 0010
Create Date: 2026-10-06
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("courses", sa.Column("link_kind", sa.String(length=16), nullable=True))
    op.add_column("courses", sa.Column("link_hint_en", sa.Text(), nullable=True))
    op.add_column("courses", sa.Column("link_hint_hi", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        batch.drop_column("link_hint_hi")
        batch.drop_column("link_hint_en")
        batch.drop_column("link_kind")
