"""add brand_color and logo columns to companies

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
Create Date: 2026-12-30 11:16:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f2a3b4c5d6e7"
down_revision: str | Sequence[str] | None = "e1f2a3b4c5d6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("companies", sa.Column("brand_color", sa.String(length=7), nullable=True))
    op.add_column("companies", sa.Column("logo_key", sa.String(length=120), nullable=True))
    op.add_column("companies", sa.Column("logo_content_type", sa.String(length=50), nullable=True))


def downgrade() -> None:
    op.drop_column("companies", "logo_content_type")
    op.drop_column("companies", "logo_key")
    op.drop_column("companies", "brand_color")
