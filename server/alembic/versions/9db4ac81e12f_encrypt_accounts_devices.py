"""Encrypt account email and device name; add hashed email lookup.

Revision ID: 9db4ac81e12f
Revises: f540a72c8e19
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

from app.core.security import encrypt_sensitive, hash_secret

revision: str = "9db4ac81e12f"
down_revision: Union[str, None] = "f540a72c8e19"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, None] = None


def upgrade() -> None:
    bind = op.get_bind()
    op.add_column("users", sa.Column("email_lookup", sa.String(64), nullable=True))
    for user_id, email in bind.execute(sa.text("SELECT id, email FROM users")).all():
        normalized = email.strip().lower()
        bind.execute(sa.text("UPDATE users SET email=:email, email_lookup=:lookup WHERE id=:id"), {
            "email": encrypt_sensitive(normalized), "lookup": hash_secret(normalized), "id": user_id,
        })
    op.drop_index("ix_users_email", table_name="users")
    with op.batch_alter_table("users") as batch:
        batch.alter_column("email", type_=sa.Text(), existing_type=sa.String(255), existing_nullable=False)
        batch.alter_column("email_lookup", nullable=False, existing_type=sa.String(64))
    op.create_index("ix_users_email_lookup", "users", ["email_lookup"], unique=True)

    with op.batch_alter_table("devices") as batch:
        batch.alter_column("name", type_=sa.Text(), existing_type=sa.String(100), existing_nullable=False)
    rows = bind.execute(sa.text("SELECT id, name FROM devices")).all()
    for device_id, name in rows:
        if not name.startswith("v1:"):
            bind.execute(sa.text("UPDATE devices SET name=:name WHERE id=:id"), {"name": encrypt_sensitive(name), "id": device_id})


def downgrade() -> None:
    bind = op.get_bind()
    from app.core.security import decrypt_sensitive
    for user_id, email in bind.execute(sa.text("SELECT id, email FROM users")).all():
        bind.execute(sa.text("UPDATE users SET email=:email WHERE id=:id"), {"email": decrypt_sensitive(email), "id": user_id})
    for device_id, name in bind.execute(sa.text("SELECT id, name FROM devices")).all():
        if name.startswith("v1:"):
            bind.execute(sa.text("UPDATE devices SET name=:name WHERE id=:id"), {"name": decrypt_sensitive(name), "id": device_id})
    op.drop_index("ix_users_email_lookup", table_name="users")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("email_lookup")
        batch.alter_column("email", type_=sa.String(255), existing_type=sa.Text(), existing_nullable=False)
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    with op.batch_alter_table("devices") as batch:
        batch.alter_column("name", type_=sa.String(100), existing_type=sa.Text(), existing_nullable=False)
