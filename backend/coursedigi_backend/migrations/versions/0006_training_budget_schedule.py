"""roles.max_training_hours and courses.schedule_hours_per_week

Revision ID: 0006
Revises: 0005
Create Date: 2026-09-24
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("roles", sa.Column("max_training_hours", sa.Integer(), nullable=True))
    op.add_column("courses", sa.Column("schedule_hours_per_week", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        batch.drop_column("schedule_hours_per_week")
    with op.batch_alter_table("roles") as batch:
        batch.drop_column("max_training_hours")
