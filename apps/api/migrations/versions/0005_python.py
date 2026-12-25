"""Python: functions for SQL, jobs in Python, and the cluster of each deployment

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

NEW = (("job_versions", "python", ""), ("deployments", "cluster", "jobs"))


def upgrade() -> None:
    for table, name, value in NEW:
        op.add_column(table, sa.Column(name, sa.Text(), nullable=False, server_default=value))
        op.alter_column(table, name, server_default=None)
    op.add_column("job_versions", sa.Column("functions", sa.JSON(), nullable=False, server_default="{}"))
    op.alter_column("job_versions", "functions", server_default=None)
    # Each task of a batch job says which functions it calls, too.
    op.execute(
        "UPDATE batch_versions SET tasks = (SELECT json_agg(task::jsonb || '{\"functions\": {}}' ORDER BY place)"
        " FROM json_array_elements(tasks) WITH ORDINALITY AS one (task, place))"
    )
    op.create_table(
        "functions",
        sa.Column("name", sa.Text(), primary_key=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("team", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Text(), nullable=False),
    )
    op.create_table(
        "function_versions",
        sa.Column("name", sa.Text(), sa.ForeignKey("functions.name", ondelete="CASCADE"), primary_key=True),
        sa.Column("number", sa.Integer(), primary_key=True),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("function_versions")
    op.drop_table("functions")
    op.execute(
        "UPDATE batch_versions SET tasks = (SELECT json_agg(task::jsonb - 'functions' ORDER BY place)"
        " FROM json_array_elements(tasks) WITH ORDINALITY AS one (task, place))"
    )
    op.drop_column("job_versions", "functions")
    for table, name, _ in NEW:
        op.drop_column(table, name)
