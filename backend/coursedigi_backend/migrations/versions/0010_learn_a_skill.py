"""learn a skill: skill_groups table, skills.group_id + skills.can_do, courses.skill_depth.
skills.yaml `skill_groups` / skill `group` / `can_do`; course `skill_depth` (CONTRACT §1, §3). All nullable.

Revision ID: 0010
Revises: 0009
Create Date: 2026-09-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "skill_groups",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("title_en", sa.String(length=255), nullable=False),
        sa.Column("title_hi", sa.String(length=255), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
        mysql_engine="InnoDB",
    )
    op.add_column("skills", sa.Column("group_id", sa.String(length=64), nullable=True))
    op.add_column("skills", sa.Column("can_do", sa.JSON(), nullable=True))
    op.add_column("courses", sa.Column("skill_depth", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        batch.drop_column("skill_depth")
    with op.batch_alter_table("skills") as batch:
        batch.drop_column("can_do")
        batch.drop_column("group_id")
    op.drop_table("skill_groups")
