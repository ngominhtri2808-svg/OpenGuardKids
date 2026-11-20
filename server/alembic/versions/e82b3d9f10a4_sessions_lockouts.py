"""Add revocable parent sessions and persistent IP login lockouts.

Revision ID: e82b3d9f10a4
Revises: c31f5c0b42a1
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e82b3d9f10a4"
down_revision: Union[str, None] = "c31f5c0b42a1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, None] = None

def upgrade() -> None:
    with op.batch_alter_table("audit_logs") as batch:
        batch.alter_column("old_values", type_=sa.Text(), existing_type=sa.JSON(), existing_nullable=True)
        batch.alter_column("new_values", type_=sa.Text(), existing_type=sa.JSON(), existing_nullable=True)
    op.create_table("user_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("jti_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("csrf_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("ix_user_sessions_jti_hash", "user_sessions", ["jti_hash"])
    op.create_index("ix_user_sessions_expires_at", "user_sessions", ["expires_at"])
    op.create_table("login_attempts",
        sa.Column("ip_key", sa.String(64), primary_key=True),
        sa.Column("failures", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("request_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

def downgrade() -> None:
    op.drop_table("login_attempts")
    op.drop_index("ix_user_sessions_expires_at", table_name="user_sessions")
    op.drop_index("ix_user_sessions_jti_hash", table_name="user_sessions")
    op.drop_index("ix_user_sessions_user_id", table_name="user_sessions")
    op.drop_table("user_sessions")
    with op.batch_alter_table("audit_logs") as batch:
        batch.alter_column("old_values", type_=sa.JSON(), existing_type=sa.Text(), existing_nullable=True)
        batch.alter_column("new_values", type_=sa.JSON(), existing_type=sa.Text(), existing_nullable=True)
