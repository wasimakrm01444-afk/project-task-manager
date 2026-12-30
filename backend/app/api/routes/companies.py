from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin, require_super_admin
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.uploads import read_validated_logo_upload, resolve_storage_path
from app.models.employee import Employee
from app.schemas.company import (
    CompanyBrandingUpdate,
    CompanyCreate,
    CompanyResponse,
    CompanyUpdate,
)
from app.services.company_service import CompanyService

router = APIRouter(prefix="/companies", tags=["Companies"])


@router.get("", response_model=list[CompanyResponse])
def list_companies(
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CompanyResponse]:
    return CompanyService(db).list_companies(current_user)


@router.post(
    "",
    response_model=CompanyResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_super_admin)],
)
def create_company(
    payload: CompanyCreate,
    db: Session = Depends(get_db),
) -> CompanyResponse:
    return CompanyService(db).create_company(payload)


@router.patch(
    "/{company_id}",
    response_model=CompanyResponse,
    dependencies=[Depends(require_super_admin)],
)
def update_company(
    company_id: int,
    payload: CompanyUpdate,
    db: Session = Depends(get_db),
) -> CompanyResponse:
    return CompanyService(db).update_company(company_id, payload)


@router.patch("/{company_id}/branding", response_model=CompanyResponse)
def update_company_branding(
    company_id: int,
    payload: CompanyBrandingUpdate,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CompanyResponse:
    return CompanyService(db).update_branding(company_id, payload, current_admin)


@router.post("/{company_id}/logo", response_model=CompanyResponse)
async def upload_company_logo(
    company_id: int,
    file: UploadFile = File(...),
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CompanyResponse:
    data, content_type, ext = await read_validated_logo_upload(file)
    return CompanyService(db).upload_logo(
        company_id,
        data=data,
        content_type=content_type,
        ext=ext,
        current_user=current_admin,
    )


@router.get("/{company_id}/logo")
def get_company_logo(
    company_id: int,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    company = CompanyService(db).get_logo(company_id, current_user)
    path = resolve_storage_path(company.logo_key or "")
    if not path.exists():
        raise NotFoundError("Company logo file not found.")
    return FileResponse(
        path=path,
        media_type=company.logo_content_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=60",
        },
    )


@router.delete("/{company_id}/logo", status_code=status.HTTP_204_NO_CONTENT)
def delete_company_logo(
    company_id: int,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    CompanyService(db).delete_logo(company_id, current_admin)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
