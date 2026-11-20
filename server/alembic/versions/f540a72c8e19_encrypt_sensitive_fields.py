"""Encrypt audit values and child names/date of birth at rest.

Revision ID: f540a72c8e19
Revises: e82b3d9f10a4
"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.security import decrypt_sensitive, encrypt_sensitive

revision: str = "f540a72c8e19"
down_revision: Union[str, None] = "e82b3d9f10a4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, None] = None


def _encrypt_column(table: str, column: str, *, json_value: bool = False) -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.text(f"SELECT id, {column} FROM {table} WHERE {column} IS NOT NULL")).all()
    for row_id, raw in rows:
        if isinstance(raw, str) and raw.startswith("v1:"):
            continue
        if json_value:
            decoded = json.loads(raw) if isinstance(raw, str) else raw
            plain = json.dumps(decoded, separators=(",", ":"), ensure_ascii=False)
        else:
            plain = str(raw)
        bind.execute(sa.text(f"UPDATE {table} SET {column} = :value WHERE id = :id"), {"value": encrypt_sensitive(plain), "id": row_id})


def _decrypt_column(table: str, column: str, *, json_value: bool = False) -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.text(f"SELECT id, {column} FROM {table} WHERE {column} IS NOT NULL")).all()
    for row_id, raw in rows:
        if not isinstance(raw, str) or not raw.startswith("v1:"):
            continue
        plain = decrypt_sensitive(raw)
        value = json.loads(plain) if json_value else plain
        bind.execute(sa.text(f"UPDATE {table} SET {column} = :value WHERE id = :id"), {"value": value, "id": row_id})


def upgrade() -> None:
    # Previous revision changed audit JSON columns to TEXT so ciphertext can be stored.
    _encrypt_column("audit_logs", "old_values", json_value=True)
    _encrypt_column("audit_logs", "new_values", json_value=True)
    with op.batch_alter_table("children") as batch:
        batch.alter_column("name", type_=sa.Text(), existing_type=sa.String(100), existing_nullable=False)
        batch.alter_column("date_of_birth", type_=sa.Text(), existing_type=sa.Date(), existing_nullable=True)
    _encrypt_column("children", "name")
    _encrypt_column("children", "date_of_birth")


def downgrade() -> None:
    _decrypt_column("children", "date_of_birth")
    _decrypt_column("children", "name")
    _decrypt_column("audit_logs", "new_values", json_value=True)
    _decrypt_column("audit_logs", "old_values", json_value=True)
    with op.batch_alter_table("children") as batch:
        batch.alter_column("name", type_=sa.String(100), existing_type=sa.Text(), existing_nullable=False)
        batch.alter_column("date_of_birth", type_=sa.Date(), existing_type=sa.Text(), existing_nullable=True)
