import argparse

from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.company import Company
from app.models.employee import Employee
from app.repositories.company_repository import CompanyRepository, DEFAULT_COMPANY_NAME


def create_admin(
    db=None,
    *,
    company_name: str | None = None,
    username: str = "admin",
    name: str = "Administrator",
    email: str = "admin@example.com",
    is_super_admin: bool | None = None,
) -> tuple[Employee, bool]:
    """Create the bootstrap Super Admin (default) or a Company Admin via CLI (safe to run twice)."""
    admin_password = get_settings().require_admin_password()
    owns_session = db is None
    session = db if db is not None else SessionLocal()

    cleaned_username = username.strip().lower()
    cleaned_email = email.strip().lower()
    cleaned_name = name.strip()
    target_super = (company_name is None) if is_super_admin is None else is_super_admin

    try:
        company_repo = CompanyRepository(session)
        if company_name:
            target_company = session.scalar(
                select(Company).where(func.lower(Company.name) == company_name.strip().lower())
            )
            if target_company is None:
                target_company = Company(name=company_name.strip())
                session.add(target_company)
                session.flush()
        else:
            target_company = company_repo.get_or_create_default()

        existing = session.scalar(
            select(Employee).where(func.lower(Employee.username) == cleaned_username)
        )
        if existing is not None:
            changed = False
            if not existing.is_admin:
                existing.is_admin = True
                changed = True
            if target_super and not existing.is_super_admin:
                existing.is_super_admin = True
                changed = True
            if changed:
                session.commit()
                session.refresh(existing)
            return existing, False

        admin = Employee(
            company_id=target_company.id,
            name=cleaned_name,
            username=cleaned_username,
            email=cleaned_email,
            role="Super Administrator" if target_super else "Company Administrator",
            is_admin=True,
            is_super_admin=target_super,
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
    parser = argparse.ArgumentParser(
        description="Create the bootstrap Super Admin (default) or a Company Admin."
    )
    parser.add_argument(
        "--company",
        default=None,
        help=f"Company name for a Company Admin (omit for Super Admin in {DEFAULT_COMPANY_NAME}).",
    )
    parser.add_argument("--username", default="admin", help="Admin username (default: admin).")
    parser.add_argument("--name", default="Administrator", help="Display name.")
    parser.add_argument("--email", default="admin@example.com", help="Admin email address.")
    args = parser.parse_args()

    admin, created = create_admin(
        company_name=args.company,
        username=args.username,
        name=args.name,
        email=args.email,
    )
    role_label = "Super Admin" if admin.is_super_admin else "Company Admin"
    if created:
        print(f"Created {role_label} account (username: {admin.username}).")
    else:
        print(f"{role_label} account already exists (username: {admin.username}).")


if __name__ == "__main__":
    main()
