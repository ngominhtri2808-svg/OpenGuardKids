"""add child timezone name

Revision ID: a47c9e2d1b63
Revises: 1363bfd4f50c
Create Date: 2026-11-16
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a47c9e2d1b63"
down_revision: Union[str, None] = "1363bfd4f50c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Dùng default để các hồ sơ trẻ đã tồn tại nhận múi giờ Việt Nam.
    op.add_column(
        "children",
        sa.Column(
            "timezone_name",
            sa.String(length=64),
            server_default="Asia/Ho_Chi_Minh",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("children", "timezone_name")
