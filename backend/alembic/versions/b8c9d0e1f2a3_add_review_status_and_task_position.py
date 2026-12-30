"""add Review status and task position column

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-12-30 09:15:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b8c9d0e1f2a3"
down_revision: str | Sequence[str] | None = "a7b8c9d0e1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # PostgreSQL requires ALTER TYPE ... ADD VALUE outside a transaction block
    # (or before the new value is referenced). Using autocommit_block is safe
    # across PostgreSQL versions and idempotent with IF NOT EXISTS.
    with op.get_context().autocommit_block():
        op.execute(
            "ALTER TYPE task_status ADD VALUE IF NOT EXISTS 'Review' AFTER 'In Progress'"
        )

    # 1. Add nullable position column first so existing rows are preserved safely.
    op.add_column("tasks", sa.Column("position", sa.Integer(), nullable=True))

    # 2. Backfill deterministic 0-based positions inside each (project_id, status) column.
    op.execute(
        """
        WITH ranked AS (
            SELECT
                id,
                ROW_NUMBER() OVER (
                    PARTITION BY project_id, status
                    ORDER BY created_at ASC, id ASC
                ) - 1 AS pos
            FROM tasks
        )
        UPDATE tasks
        SET position = ranked.pos
        FROM ranked
        WHERE tasks.id = ranked.id
          AND tasks.position IS NULL
        """
    )

    # 3. Enforce NOT NULL + default 0 and add board ordering index.
    op.alter_column(
        "tasks",
        "position",
        existing_type=sa.Integer(),
        nullable=False,
        server_default="0",
    )
    op.create_index(
        "ix_tasks_project_status_position",
        "tasks",
        ["project_id", "status", "position"],
    )


def downgrade() -> None:
    op.drop_index("ix_tasks_project_status_position", table_name="tasks")
    op.drop_column("tasks", "position")
    # Note: PostgreSQL does not support removing a single enum value in place
    # without recreating the type. Leaving 'Review' in task_status preserves
    # existing data and avoids destructive downgrades.
