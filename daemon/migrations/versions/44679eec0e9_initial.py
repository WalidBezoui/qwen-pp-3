"""Initial migration — all core tables."""

revision = "44679eec0e9"
down_revision = None
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa
from sqlalchemy import engine_from_config, pool


def upgrade():
    op.create_table(
        "event_store",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=128), nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("turn_id", sa.String(length=64), nullable=True),
        sa.Column("tool_call_id", sa.String(length=64), nullable=True),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("nonce", sa.String(length=128), nullable=True),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_event_store_event_type"), "event_store", ["event_type"], unique=False)
    op.create_index(op.f("ix_event_store_run_id"), "event_store", ["run_id"], unique=False)

    op.create_table(
        "runs",
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("session_nonce", sa.String(length=128), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False),
        sa.Column("protocol_version", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("bound_tab_id", sa.String(length=128), nullable=True),
        sa.Column("task_summary", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_index(op.f("ix_runs_state"), "runs", ["state"], unique=False)

    op.create_table(
        "idempotency",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tool_call_signature", sa.String(length=256), nullable=False),
        sa.Column("last_result_json", sa.Text(), nullable=False),
        sa.Column("executed_at", sa.DateTime(), nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tool_call_signature"),
    )
    op.create_index(op.f("ix_idempotency_tool_call_signature"), "idempotency", ["tool_call_signature"], unique=True)
    op.create_index(op.f("ix_idempotency_run_id"), "idempotency", ["run_id"], unique=False)

    op.create_table(
        "approvals",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("turn_id", sa.String(length=64), nullable=False),
        sa.Column("tool_call_id", sa.String(length=64), nullable=False),
        sa.Column("action_name", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("requested_at", sa.DateTime(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_approvals_run_id"), "approvals", ["run_id"], unique=False)
    op.create_index(op.f("ix_approvals_tool_call_id"), "approvals", ["tool_call_id"], unique=False)

    op.create_table(
        "artifact_metadata",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("artifact_path", sa.String(length=512), nullable=False),
        sa.Column("artifact_type", sa.String(length=64), nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("artifact_path"),
    )
    op.create_index(op.f("ix_artifact_metadata_artifact_path"), "artifact_metadata", ["artifact_path"], unique=True)
    op.create_index(op.f("ix_artifact_metadata_run_id"), "artifact_metadata", ["run_id"], unique=False)

    op.create_table(
        "memory",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("memory_key", sa.String(length=256), nullable=False),
        sa.Column("memory_content", sa.Text(), nullable=False),
        sa.Column("memory_type", sa.String(length=64), nullable=True),
        sa.Column("tags_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("memory_key"),
    )
    # FTS5 virtual table for memory content search
    op.execute("CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(memory_key, memory_content, tags_json)")

    op.create_index(op.f("ix_memory_memory_key"), "memory", ["memory_key"], unique=True)


def downgrade():
    op.execute("DROP TABLE IF EXISTS memory_fts")
    op.drop_table("memory")
    op.drop_table("artifact_metadata")
    op.drop_table("approvals")
    op.drop_table("idempotency")
    op.drop_table("runs")
    op.drop_table("event_store")
