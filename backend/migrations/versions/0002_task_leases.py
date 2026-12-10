"""Add task leases and bounded retry attempts.

Revision ID: 0002_task_leases
Revises: 0001_initial_schema
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_task_leases"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_tasks", sa.Column("lease_expires_at", sa.DateTime(), nullable=True))
    op.add_column("agent_tasks", sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("agent_tasks", sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"))
    op.create_index("ix_agent_tasks_lease_expires_at", "agent_tasks", ["lease_expires_at"])


def downgrade() -> None:
    op.drop_index("ix_agent_tasks_lease_expires_at", table_name="agent_tasks")
    op.drop_column("agent_tasks", "max_attempts")
    op.drop_column("agent_tasks", "attempt_count")
    op.drop_column("agent_tasks", "lease_expires_at")
