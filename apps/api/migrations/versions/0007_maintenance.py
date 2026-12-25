"""Looking after the lake: the size of each table, and the work on its files

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def _table() -> sa.ForeignKey:
    return sa.ForeignKey("stream_tables.id", ondelete="CASCADE")


def upgrade() -> None:
    op.create_table(
        "table_sizes",
        sa.Column("table_id", sa.Text(), _table(), primary_key=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("numbers", sa.JSON(), nullable=False),
    )
    op.create_table(
        "maintenance_runs",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("table_id", sa.Text(), _table(), nullable=False, index=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("asked_by", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column("flink_job_id", sa.Text()),
        sa.Column("before", sa.JSON()),
        sa.Column("after", sa.JSON()),
        sa.Column("deleted_files", sa.Integer()),
        sa.Column("note", sa.Text(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("maintenance_runs")
    op.drop_table("table_sizes")
