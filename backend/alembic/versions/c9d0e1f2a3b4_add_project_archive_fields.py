"""add archived_at and archived_by to projects

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2026-12-30 09:35:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c9d0e1f2a3b4"
down_revision: str | Sequence[str] | None = "b8c9d0e1f2a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "projects",
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "projects",
        sa.Column(
            "archived_by",
            sa.Integer(),
            sa.ForeignKey("employees.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_projects_archived_at", "projects", ["archived_at"])
    op.create_index("ix_projects_archived_by", "projects", ["archived_by"])


def downgrade() -> None:
    op.drop_index("ix_projects_archived_by", table_name="projects")
    op.drop_index("ix_projects_archived_at", table_name="projects")
    op.drop_column("projects", "archived_by")
    op.drop_column("projects", "archived_at")
