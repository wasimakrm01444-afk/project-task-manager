from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.company import Company
from app.models.employee import Employee
from app.repositories.company_repository import CompanyRepository
from app.schemas.company import CompanyCreate, CompanyUpdate


class CompanyService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CompanyRepository(db)

    def list_companies(self, current_user: Employee) -> list[Company]:
        """Super Admin sees all companies; everyone else sees only their own."""
        if current_user.is_super_admin:
            return self.repo.list_all()
        company = self.repo.get_by_id(current_user.company_id)
        return [company] if company is not None else []

    def get_company(self, company_id: int) -> Company:
        company = self.repo.get_by_id(company_id)
        if company is None:
            raise NotFoundError(f"Company with id {company_id} not found.")
        return company

    def create_company(self, data: CompanyCreate) -> Company:
        if self.repo.get_by_name(data.name) is not None:
            raise ConflictError("A company with this name already exists.")

        company = Company(name=data.name)
        try:
            self.repo.add(company)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("A company with this name already exists.") from exc

        self.db.refresh(company)
        return company

    def update_company(self, company_id: int, data: CompanyUpdate) -> Company:
        company = self.get_company(company_id)
        existing = self.repo.get_by_name(data.name)
        if existing is not None and existing.id != company.id:
            raise ConflictError("A company with this name already exists.")

        company.name = data.name
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("A company with this name already exists.") from exc

        self.db.refresh(company)
        return company
