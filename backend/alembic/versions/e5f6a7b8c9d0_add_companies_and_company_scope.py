"""add companies table and company_id on employees and projects

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-12-29 19:58:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e5f6a7b8c9d0"
down_revision: str | Sequence[str] | None = "d4e5f6a7b8c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_COMPANY_NAME = "Default Company"


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=150), nullable=False, unique=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    conn = op.get_bind()
    default_company_id = conn.execute(
        sa.text("SELECT id FROM companies WHERE name = :name"),
        {"name": DEFAULT_COMPANY_NAME},
    ).scalar()
    if default_company_id is None:
        default_company_id = conn.execute(
            sa.text(
                "INSERT INTO companies (name) VALUES (:name) RETURNING id"
            ),
            {"name": DEFAULT_COMPANY_NAME},
        ).scalar_one()

    op.add_column("employees", sa.Column("company_id", sa.Integer(), nullable=True))
    op.add_column("projects", sa.Column("company_id", sa.Integer(), nullable=True))

    conn.execute(
        sa.text("UPDATE employees SET company_id = :cid WHERE company_id IS NULL"),
        {"cid": default_company_id},
    )
    conn.execute(
        sa.text("UPDATE projects SET company_id = :cid WHERE company_id IS NULL"),
        {"cid": default_company_id},
    )

    op.alter_column("employees", "company_id", nullable=False)
    op.alter_column("projects", "company_id", nullable=False)

    op.create_foreign_key(
        "fk_employees_company_id_companies",
        "employees",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_projects_company_id_companies",
        "projects",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_employees_company_id", "employees", ["company_id"])
    op.create_index("ix_projects_company_id", "projects", ["company_id"])


def downgrade() -> None:
    op.drop_index("ix_projects_company_id", table_name="projects")
    op.drop_index("ix_employees_company_id", table_name="employees")
    op.drop_constraint("fk_projects_company_id_companies", "projects", type_="foreignkey")
    op.drop_constraint("fk_employees_company_id_companies", "employees", type_="foreignkey")
    op.drop_column("projects", "company_id")
    op.drop_column("employees", "company_id")
    op.drop_table("companies")
