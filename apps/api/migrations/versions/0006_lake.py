"""The lake: its tables, connections that are followed, copies, and a place for the catalog

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

NEW = (("stream_tables", "lake", sa.Boolean(), "false"), ("connections", "follow", sa.Boolean(), "false"))


def upgrade() -> None:
    # The Iceberg catalog fills it. In the same database, so one backup has both.
    op.execute("CREATE SCHEMA IF NOT EXISTS polaris_schema")
    for table, name, kind, value in (*NEW, ("job_versions", "output_columns", sa.JSON(), "[]")):
        op.add_column(table, sa.Column(name, kind, nullable=False, server_default=value))
        op.alter_column(table, name, server_default=None)
    op.create_table(
        "ingestions",
        sa.Column("job_id", sa.Text(), sa.ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("source_id", sa.Text(), sa.ForeignKey("stream_tables.id", ondelete="CASCADE"), nullable=False),
        sa.Column("table_id", sa.Text(), sa.ForeignKey("stream_tables.id", ondelete="CASCADE"), nullable=False),
        sa.Column("known", sa.JSON(), nullable=False),
        sa.Column("changes", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    """The tables of the catalog stay: without them, nobody finds the files of the lake again."""
    op.drop_table("ingestions")
    op.drop_column("job_versions", "output_columns")
    for table, name, *_ in NEW:
        op.drop_column(table, name)
