"""Add provider columns for v1.8 multi-brain support."""

revision = "b2c3d4e5f6a7"
down_revision = "44679eec0e9"
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa


def upgrade():
    # Add provider to runs table — invariant 9 requires event sourcing completeness
    with op.batch_alter_table("runs") as batch:
        batch.add_column(sa.Column("provider", sa.String(length=32), nullable=False, server_default="qwen"))
        batch.add_column(sa.Column("bound_provider", sa.String(length=32), nullable=True))
    # Index for filtering runs by provider
    op.create_index("ix_runs_provider", "runs", ["provider"])

    # Optionally add provider to event_store for audit trail (nullable for backward compat old events)
    with op.batch_alter_table("event_store") as batch:
        batch.add_column(sa.Column("provider", sa.String(length=32), nullable=True))


def downgrade():
    op.drop_index("ix_runs_provider", table_name="runs")
    with op.batch_alter_table("runs") as batch:
        batch.drop_column("bound_provider")
        batch.drop_column("provider")
    with op.batch_alter_table("event_store") as batch:
        batch.drop_column("provider")
