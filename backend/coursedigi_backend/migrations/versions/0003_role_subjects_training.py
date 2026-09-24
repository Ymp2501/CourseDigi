"""roles.preferred_subjects (JSON) and roles.min_training_hours

Revision ID: 0003
Revises: 0002
Create Date: 2026-09-24
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("roles", sa.Column("preferred_subjects", sa.JSON(), nullable=True))
    op.add_column("roles", sa.Column("min_training_hours", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("roles") as batch:
        batch.drop_column("min_training_hours")
        batch.drop_column("preferred_subjects")
