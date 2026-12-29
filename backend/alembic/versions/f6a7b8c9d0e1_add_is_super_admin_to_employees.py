"""add is_super_admin to employees and promote existing admin

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-12-29 19:58:30.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f6a7b8c9d0e1"
down_revision: str | Sequence[str] | None = "e5f6a7b8c9d0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "employees",
        sa.Column(
            "is_super_admin",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    conn = op.get_bind()
    conn.execute(
        sa.text(
            "UPDATE employees SET is_super_admin = true "
            "WHERE lower(username) = 'admin' AND is_admin = true"
        )
    )


def downgrade() -> None:
    op.drop_column("employees", "is_super_admin")
