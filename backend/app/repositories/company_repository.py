from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.company import Company
from app.repositories.base import BaseRepository

DEFAULT_COMPANY_NAME = "Default Company"


class CompanyRepository(BaseRepository[Company]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, Company)

    def get_by_name(self, name: str) -> Company | None:
        stmt = select(Company).where(func.lower(Company.name) == name.strip().lower())
        return self.db.scalar(stmt)

    def list_all(self) -> list[Company]:
        stmt = select(Company).order_by(Company.id.asc())
        return list(self.db.scalars(stmt).all())

    def get_default_company(self) -> Company | None:
        company = self.get_by_name(DEFAULT_COMPANY_NAME)
        if company is not None:
            return company
        return self.db.scalar(select(Company).order_by(Company.id.asc()).limit(1))

    def get_or_create_default(self) -> Company:
        company = self.get_by_name(DEFAULT_COMPANY_NAME)
        if company is not None:
            return company
        company = Company(name=DEFAULT_COMPANY_NAME)
        self.db.add(company)
        self.db.flush()
        return company
