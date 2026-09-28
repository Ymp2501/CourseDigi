"""jobs: job_listings (individual postings from listable sources only), job_post_counts (daily counts from
all sources), roles.search_phrase (external job-search links). Scraper exports, CONTRACT §4b.

Revision ID: 0008
Revises: 0007
Create Date: 2026-09-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "job_listings",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("city_id", sa.String(length=64), nullable=False),
        sa.Column("role_id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("company", sa.String(length=255), nullable=True),
        sa.Column("locality", sa.String(length=255), nullable=True),
        sa.Column("salary_text", sa.String(length=255), nullable=True),
        sa.Column("experience_text", sa.String(length=255), nullable=True),
        sa.Column("employment_type", sa.String(length=255), nullable=True),
        sa.Column("posted_on", sa.Date(), nullable=True),
        sa.Column("seen_on", sa.Date(), nullable=False),
        sa.Column("listed_on", sa.Date(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("source_domain", sa.String(length=255), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["city_id"], ["cities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
        mysql_engine="InnoDB",
    )
    op.create_index("ix_job_listings_city_role", "job_listings", ["city_id", "role_id", "listed_on"], unique=False)
    op.create_index("ix_job_listings_role", "job_listings", ["role_id", "listed_on"], unique=False)
    op.create_index("ix_job_listings_listed_on", "job_listings", ["listed_on"], unique=False)
    op.create_table(
        "job_post_counts",
        sa.Column("city_id", sa.String(length=64), nullable=False),
        sa.Column("role_id", sa.String(length=64), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["city_id"], ["cities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("city_id", "role_id", "day"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
        mysql_engine="InnoDB",
    )
    op.create_index("ix_job_post_counts_role", "job_post_counts", ["role_id", "day"], unique=False)
    op.add_column("roles", sa.Column("search_phrase", sa.String(length=64), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("roles") as batch:
        batch.drop_column("search_phrase")
    op.drop_table("job_post_counts")
    op.drop_table("job_listings")
