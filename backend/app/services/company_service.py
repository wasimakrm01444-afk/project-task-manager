from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.uploads import delete_upload_file, save_upload_bytes
from app.models.company import Company
from app.models.employee import Employee
from app.repositories.company_repository import CompanyRepository
from app.schemas.company import CompanyBrandingUpdate, CompanyCreate, CompanyUpdate


class CompanyService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CompanyRepository(db)

    def _get_scoped_company_for_read(
        self,
        company_id: int,
        current_user: Employee,
    ) -> Company:
        company = self.get_company(company_id)
        if not current_user.is_super_admin and company.id != current_user.company_id:
            raise NotFoundError(f"Company with id {company_id} not found.")
        return company

    def _get_scoped_company_for_branding(
        self,
        company_id: int,
        current_user: Employee,
    ) -> Company:
        if not current_user.is_admin:
            raise ForbiddenError("Only administrators can manage company branding.")
        company = self.get_company(company_id)
        if not current_user.is_super_admin and company.id != current_user.company_id:
            raise NotFoundError(f"Company with id {company_id} not found.")
        return company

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

    def update_branding(
        self,
        company_id: int,
        data: CompanyBrandingUpdate,
        current_user: Employee,
    ) -> Company:
        company = self._get_scoped_company_for_branding(company_id, current_user)
        company.brand_color = data.brand_color
        self.db.commit()
        self.db.refresh(company)
        return company

    def upload_logo(
        self,
        company_id: int,
        *,
        data: bytes,
        content_type: str,
        ext: str,
        current_user: Employee,
    ) -> Company:
        company = self._get_scoped_company_for_branding(company_id, current_user)
        old_key = company.logo_key
        new_key = save_upload_bytes(data, ext)
        company.logo_key = new_key
        company.logo_content_type = content_type
        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            delete_upload_file(new_key)
            raise

        if old_key and old_key != new_key:
            delete_upload_file(old_key)
        self.db.refresh(company)
        return company

    def get_logo(self, company_id: int, current_user: Employee) -> Company:
        company = self._get_scoped_company_for_read(company_id, current_user)
        if not company.logo_key or not company.logo_content_type:
            raise NotFoundError("Company logo not found.")
        return company

    def delete_logo(self, company_id: int, current_user: Employee) -> None:
        company = self._get_scoped_company_for_branding(company_id, current_user)
        old_key = company.logo_key
        company.logo_key = None
        company.logo_content_type = None
        self.db.commit()
        if old_key:
            delete_upload_file(old_key)
