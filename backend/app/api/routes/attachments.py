from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.uploads import read_validated_upload, resolve_storage_path
from app.models.employee import Employee
from app.schemas.attachment import (
    AttachmentResponse,
    BenchCandidateResponse,
    ProjectMemberCreate,
    ProjectMemberResponse,
)
from app.services.attachment_service import AttachmentService

router = APIRouter(
    tags=["Members & Attachments"],
    dependencies=[Depends(get_current_user)],
)


@router.get(
    "/projects/{project_id}/members",
    response_model=list[ProjectMemberResponse],
)
def list_project_members(
    project_id: int,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectMemberResponse]:
    return AttachmentService(db).list_members(project_id, current_user)


@router.get(
    "/projects/{project_id}/bench-candidates",
    response_model=list[BenchCandidateResponse],
)
def list_bench_candidates(
    project_id: int,
    qualification: str | None = None,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[BenchCandidateResponse]:
    return AttachmentService(db).list_bench_candidates(
        project_id,
        current_admin,
        qualification=qualification,
    )


@router.post(
    "/projects/{project_id}/members",
    response_model=ProjectMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_project_member(
    project_id: int,
    payload: ProjectMemberCreate,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ProjectMemberResponse:
    return AttachmentService(db).add_member(project_id, payload.employee_id, current_admin)


@router.delete(
    "/projects/{project_id}/members/{employee_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_project_member(
    project_id: int,
    employee_id: int,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    AttachmentService(db).remove_member(project_id, employee_id, current_admin)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/projects/{project_id}/attachments",
    response_model=list[AttachmentResponse],
)
def list_project_attachments(
    project_id: int,
    task_id: int | None = None,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AttachmentResponse]:
    return AttachmentService(db).list_attachments(
        project_id,
        current_user,
        task_id=task_id,
    )


@router.post(
    "/projects/{project_id}/attachments",
    response_model=AttachmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_project_attachment(
    project_id: int,
    file: UploadFile = File(...),
    task_id: int | None = Form(default=None),
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttachmentResponse:
    data, original_filename, content_type, ext = await read_validated_upload(file)
    return AttachmentService(db).create_attachment(
        project_id,
        current_user=current_user,
        data=data,
        original_filename=original_filename,
        content_type=content_type,
        ext=ext,
        task_id=task_id,
    )


@router.get("/attachments/{attachment_id}/download")
def download_attachment(
    attachment_id: int,
    inline: bool = False,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    attachment = AttachmentService(db).get_attachment_for_download(attachment_id, current_user)
    file_path = resolve_storage_path(attachment.storage_key)
    if not file_path.exists():
        raise NotFoundError("Stored attachment file not found.")

    disposition = "inline" if (inline and attachment.content_type.startswith("image/")) else "attachment"
    safe_ascii = quote(attachment.original_filename, safe=".-_")
    return FileResponse(
        path=file_path,
        media_type=attachment.content_type,
        headers={
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{safe_ascii}",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    attachment_id: int,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    AttachmentService(db).delete_attachment(attachment_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
