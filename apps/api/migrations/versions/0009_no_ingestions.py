"""Copies into the lake are normal jobs. Their jobs and tables stay

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("ingestions")


def downgrade() -> None:
    op.create_table(
        "ingestions",
        sa.Column("job_id", sa.Text(), sa.ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("source_id", sa.Text(), sa.ForeignKey("stream_tables.id", ondelete="CASCADE"), nullable=False),
        sa.Column("table_id", sa.Text(), sa.ForeignKey("stream_tables.id", ondelete="CASCADE"), nullable=False),
        sa.Column("known", sa.JSON(), nullable=False),
        sa.Column("changes", sa.JSON(), nullable=False),
    )
