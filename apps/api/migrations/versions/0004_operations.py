"""Operations: roles, teams, reviews, audit log, alerts, samples of jobs

What exists already belongs to the Data Team and is approved. Who can sign in already is an admin, because until now
everybody could do everything.

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

TEAM = "Data Team"
WITH_A_TEAM = ("users", "stream_tables", "jobs", "batch_jobs")
VERSIONS = ("job_versions", "batch_versions")


def _add(table: str, name: str, value: str) -> None:
    """A new column, with this value in the rows that are there."""
    op.add_column(table, sa.Column(name, sa.Text(), nullable=False, server_default=value))
    op.alter_column(table, name, server_default=None)


def upgrade() -> None:
    _add("users", "role", "admin")
    for table in WITH_A_TEAM:
        _add(table, "team", TEAM)
    for table in VERSIONS:
        _add(table, "review", "approved")
        _add(table, "review_note", "")
        op.add_column(table, sa.Column("reviewed_by", sa.Text(), nullable=True))
        op.execute(f"UPDATE {table} SET reviewed_by = created_by")
    op.create_table(
        "audit_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("who", sa.Text(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("thing", sa.Text(), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "alert_channels",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("team", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "alerts",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("team", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("page", sa.Text(), nullable=False),
        sa.Column("sent", sa.Boolean(), nullable=False),
        sa.Column("problem", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_alerts_at"), "alerts", ["at"])
    op.create_table(
        "job_samples",
        sa.Column("deployment_id", sa.Text(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_per_second", sa.Float(), nullable=False),
        sa.Column("written_per_second", sa.Float(), nullable=False),
        sa.Column("waiting", sa.BigInteger(), nullable=False),
        sa.Column("busy_percent", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["deployment_id"], ["deployments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("deployment_id", "at"),
    )
    op.create_table(
        "unused_states",
        sa.Column("path", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("path"),
    )


def downgrade() -> None:
    for table in ("unused_states", "job_samples", "alerts", "alert_channels", "audit_events"):
        op.drop_table(table)
    for table in VERSIONS:
        for column in ("reviewed_by", "review_note", "review"):
            op.drop_column(table, column)
    for table in WITH_A_TEAM:
        op.drop_column(table, "team")
    op.drop_column("users", "role")
