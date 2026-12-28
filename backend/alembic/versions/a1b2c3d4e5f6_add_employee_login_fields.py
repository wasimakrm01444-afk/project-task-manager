"""add employee login fields

Revision ID: a1b2c3d4e5f6
Revises: fe8cf6a2427f
Create Date: 2026-12-28 09:10:00.000000
"""
from collections.abc import Sequence
import re

import sqlalchemy as sa
from alembic import op

from app.core.config import get_settings
from app.core.security import hash_password

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: str | Sequence[str] | None = "fe8cf6a2427f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KNOWN_USERNAMES = {
    "aarav.sharma@example.com": "aarav",
    "priya.nair@example.com": "priya",
    "rohan.verma@example.com": "rohan",
    "meera.iyer@example.com": "meera",
}


def _make_username(email: str, emp_id: int, used: set[str]) -> str:
    lower_email = email.lower().strip()
    base = KNOWN_USERNAMES.get(lower_email)
    if not base:
        prefix = lower_email.split("@", 1)[0]
        base = re.sub(r"[^a-z0-9._-]", "", prefix) or f"user{emp_id}"
    base = base[:50]

    candidate = base
    if candidate in used:
        candidate = f"{base}_{emp_id}"[:60]
    used.add(candidate)
    return candidate


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, email FROM employees ORDER BY id ASC")).fetchall()

    # Fail cleanly before altering the table if existing rows need the demo password.
    password_hash: str | None = None
    if rows:
        demo_password = get_settings().require_demo_password()
        password_hash = hash_password(demo_password)

    # Step 1: add nullable columns so existing rows are preserved.
    op.add_column("employees", sa.Column("username", sa.String(length=60), nullable=True))
    op.add_column("employees", sa.Column("password_hash", sa.String(length=255), nullable=True))

    # Step 2: backfill existing employees without deleting any data.
    used_usernames: set[str] = set()
    for emp_id, email in rows:
        username = _make_username(email, emp_id, used_usernames)
        bind.execute(
            sa.text(
                "UPDATE employees "
                "SET username = :username, password_hash = :password_hash "
                "WHERE id = :emp_id"
            ),
            {"username": username, "password_hash": password_hash, "emp_id": emp_id},
        )

    # Step 3: enforce NOT NULL and UNIQUE constraints after backfill.
    op.alter_column("employees", "username", nullable=False)
    op.alter_column("employees", "password_hash", nullable=False)
    op.create_unique_constraint(op.f("uq_employees_username"), "employees", ["username"])


def downgrade() -> None:
    op.drop_constraint(op.f("uq_employees_username"), "employees", type_="unique")
    op.drop_column("employees", "password_hash")
    op.drop_column("employees", "username")
