"""courses: how cost_inr is made up (cost_type, cost_estimate, subscription / yearly parts, trial, aid, audit).
CONTRACT §3 "Cost detail". All nullable: free and unknown-cost courses leave them empty.

Revision ID: 0009
Revises: 0008
Create Date: 2026-09-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = (
    ("cost_type", lambda: sa.String(length=16)),
    ("cost_estimate", sa.Boolean),
    ("monthly_inr", sa.Integer),
    ("months", sa.JSON),
    ("yearly_inr", sa.Integer),
    ("years", sa.Integer),
    ("free_trial_days", sa.Integer),
    ("financial_aid", sa.Boolean),
    ("audit_free", sa.Boolean),
)


def upgrade() -> None:
    for name, type_ in COLUMNS:
        op.add_column("courses", sa.Column(name, type_(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        for name, _ in reversed(COLUMNS):
            batch.drop_column(name)
