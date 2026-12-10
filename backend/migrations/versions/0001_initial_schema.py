"""Create the initial AI Agents HQ schema.

Revision ID: 0001_initial_schema
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "owners",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=512), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_owners_email", "owners", ["email"])

    op.create_table(
        "owner_sessions",
        sa.Column("token_hash", sa.String(length=64), primary_key=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("owners.id"), nullable=False),
        sa.Column("csrf_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_owner_sessions_owner_id", "owner_sessions", ["owner_id"])
    op.create_index("ix_owner_sessions_expires_at", "owner_sessions", ["expires_at"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_audit_events_action", "audit_events", ["action"])
    op.create_index("ix_audit_events_created_at", "audit_events", ["created_at"])

    op.create_table(
        "permission_grants",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("actor_type", sa.String(length=32), nullable=False),
        sa.Column("actor_id", sa.String(length=128), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("resource", sa.String(length=255), nullable=False),
        sa.Column("granted_by_owner_id", sa.Integer(), sa.ForeignKey("owners.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_permission_grants_actor_type", "permission_grants", ["actor_type"])
    op.create_index("ix_permission_grants_actor_id", "permission_grants", ["actor_id"])
    op.create_index("ix_permission_grants_action", "permission_grants", ["action"])

    op.create_table(
        "owner_approvals",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("actor_type", sa.String(length=32), nullable=False),
        sa.Column("actor_id", sa.String(length=128), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("resource", sa.String(length=255), nullable=False),
        sa.Column("approved_by_owner_id", sa.Integer(), sa.ForeignKey("owners.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_owner_approvals_actor_type", "owner_approvals", ["actor_type"])
    op.create_index("ix_owner_approvals_actor_id", "owner_approvals", ["actor_id"])
    op.create_index("ix_owner_approvals_action", "owner_approvals", ["action"])
    op.create_index("ix_owner_approvals_expires_at", "owner_approvals", ["expires_at"])

    op.create_table(
        "agent_registry",
        sa.Column("agent_id", sa.String(length=16), primary_key=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("agent_type", sa.String(length=32), nullable=False),
        sa.Column("department", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=160), nullable=False),
        sa.Column("responsibilities", sa.Text(), nullable=False),
        sa.Column("reports_to", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_agent_registry_agent_type", "agent_registry", ["agent_type"])
    op.create_index("ix_agent_registry_department", "agent_registry", ["department"])
    op.create_index("ix_agent_registry_status", "agent_registry", ["status"])

    op.create_table(
        "knowledge_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("source", sa.String(length=255), nullable=False),
        sa.Column("sensitivity", sa.String(length=24), nullable=False),
        sa.Column("created_by_owner_id", sa.Integer(), sa.ForeignKey("owners.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("archived_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_knowledge_records_title", "knowledge_records", ["title"])
    op.create_index("ix_knowledge_records_category", "knowledge_records", ["category"])

    op.create_table(
        "agent_credentials",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("agent_id", sa.String(length=16), sa.ForeignKey("agent_registry.agent_id"), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_by_owner_id", sa.Integer(), sa.ForeignKey("owners.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_agent_credentials_agent_id", "agent_credentials", ["agent_id"])
    op.create_index("ix_agent_credentials_token_hash", "agent_credentials", ["token_hash"])
    op.create_index("ix_agent_credentials_expires_at", "agent_credentials", ["expires_at"])

    op.create_table(
        "agent_tasks",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("input_text", sa.Text(), nullable=False),
        sa.Column("assigned_agent_id", sa.String(length=16), sa.ForeignKey("agent_registry.agent_id"), nullable=False),
        sa.Column("parent_task_id", sa.String(length=36), sa.ForeignKey("agent_tasks.id"), nullable=True),
        sa.Column("created_by_agent_id", sa.String(length=16), nullable=True),
        sa.Column("created_by_owner_id", sa.Integer(), sa.ForeignKey("owners.id"), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("result_text", sa.Text(), nullable=True),
        sa.Column("failure_reason", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("claimed_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_agent_tasks_assigned_agent_id", "agent_tasks", ["assigned_agent_id"])
    op.create_index("ix_agent_tasks_parent_task_id", "agent_tasks", ["parent_task_id"])
    op.create_index("ix_agent_tasks_created_by_agent_id", "agent_tasks", ["created_by_agent_id"])
    op.create_index("ix_agent_tasks_status", "agent_tasks", ["status"])

    op.create_table(
        "login_attempts",
        sa.Column("key_hash", sa.String(length=64), primary_key=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("window_started_at", sa.DateTime(), nullable=False),
        sa.Column("blocked_until", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("login_attempts")
    op.drop_index("ix_agent_tasks_status", table_name="agent_tasks")
    op.drop_index("ix_agent_tasks_created_by_agent_id", table_name="agent_tasks")
    op.drop_index("ix_agent_tasks_parent_task_id", table_name="agent_tasks")
    op.drop_index("ix_agent_tasks_assigned_agent_id", table_name="agent_tasks")
    op.drop_table("agent_tasks")
    op.drop_index("ix_agent_credentials_expires_at", table_name="agent_credentials")
    op.drop_index("ix_agent_credentials_token_hash", table_name="agent_credentials")
    op.drop_index("ix_agent_credentials_agent_id", table_name="agent_credentials")
    op.drop_table("agent_credentials")
    op.drop_index("ix_knowledge_records_category", table_name="knowledge_records")
    op.drop_index("ix_knowledge_records_title", table_name="knowledge_records")
    op.drop_table("knowledge_records")
    op.drop_index("ix_agent_registry_status", table_name="agent_registry")
    op.drop_index("ix_agent_registry_department", table_name="agent_registry")
    op.drop_index("ix_agent_registry_agent_type", table_name="agent_registry")
    op.drop_table("agent_registry")
    op.drop_index("ix_owner_approvals_expires_at", table_name="owner_approvals")
    op.drop_index("ix_owner_approvals_action", table_name="owner_approvals")
    op.drop_index("ix_owner_approvals_actor_id", table_name="owner_approvals")
    op.drop_index("ix_owner_approvals_actor_type", table_name="owner_approvals")
    op.drop_table("owner_approvals")
    op.drop_index("ix_permission_grants_action", table_name="permission_grants")
    op.drop_index("ix_permission_grants_actor_id", table_name="permission_grants")
    op.drop_index("ix_permission_grants_actor_type", table_name="permission_grants")
    op.drop_table("permission_grants")
    op.drop_index("ix_audit_events_created_at", table_name="audit_events")
    op.drop_index("ix_audit_events_action", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_index("ix_owner_sessions_expires_at", table_name="owner_sessions")
    op.drop_index("ix_owner_sessions_owner_id", table_name="owner_sessions")
    op.drop_table("owner_sessions")
    op.drop_index("ix_owners_email", table_name="owners")
    op.drop_table("owners")
