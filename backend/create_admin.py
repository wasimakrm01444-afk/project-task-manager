from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.employee import Employee


def create_admin(db=None) -> tuple[Employee, bool]:
    """Create the 'admin' account if missing (safe to run more than once)."""
    admin_password = get_settings().require_admin_password()
    owns_session = db is None
    session = db if db is not None else SessionLocal()

    try:
        existing = session.scalar(select(Employee).where(Employee.username == "admin"))
        if existing is not None:
            if not existing.is_admin:
                existing.is_admin = True
                session.commit()
                session.refresh(existing)
            return existing, False

        admin = Employee(
            name="Administrator",
            username="admin",
            email="admin@example.com",
            role="Administrator",
            is_admin=True,
            password_hash=hash_password(admin_password),
        )
        session.add(admin)
        session.commit()
        session.refresh(admin)
        return admin, True
    except Exception:
        if owns_session:
            session.rollback()
        raise
    finally:
        if owns_session:
            session.close()


def main() -> None:
    _admin, created = create_admin()
    if created:
        print("Created admin account (username: admin).")
    else:
        print("Admin account already exists (username: admin).")


if __name__ == "__main__":
    main()
