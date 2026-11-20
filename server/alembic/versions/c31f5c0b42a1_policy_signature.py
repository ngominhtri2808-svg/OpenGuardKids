"""Add policy integrity signature.

Revision ID: c31f5c0b42a1
Revises: a47c9e2d1b63
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c31f5c0b42a1"
down_revision: Union[str, None] = "a47c9e2d1b63"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.add_column("policies", sa.Column("signature", sa.String(length=64), nullable=True))

def downgrade() -> None:
    op.drop_column("policies", "signature")
