from sqlalchemy.orm import Session

from app.core.exceptions import (
    BusinessValidationError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.core.permissions import can_access_project, can_assign_employee_to_project
from app.core.uploads import delete_upload_file, save_upload_bytes
from app.models.attachment import Attachment
from app.models.employee import Employee
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.repositories.attachment_repository import AttachmentRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.project_member_repository import ProjectMemberRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.attachment import (
    AttachmentResponse,
    BenchCandidateResponse,
    ProjectMemberResponse,
)


class AttachmentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AttachmentRepository(db)
        self.project_repo = ProjectRepository(db)
        self.member_repo = ProjectMemberRepository(db)
        self.employee_repo = EmployeeRepository(db)
        self.task_repo = TaskRepository(db)

    def _get_scoped_project(self, project_id: int, current_user: Employee) -> Project:
        project = self.project_repo.get_by_id(project_id)
        if project is None or not can_access_project(current_user, project):
            raise NotFoundError(f"Project with id {project_id} not found.")
        return project

    def _ensure_not_archived(self, project: Project) -> None:
        if project.archived_at is not None:
            raise ConflictError(
                "This project is archived and read-only. Restore the project to make changes."
            )

    def _ensure_member_or_admin(self, project: Project, current_user: Employee) -> None:
        if current_user.is_admin:
            return
        if not self.member_repo.is_member(project.id, current_user.id):
            raise ForbiddenError("Only project members and admins can perform this action.")

    def _to_member_response(
        self,
        member: ProjectMember,
        project_company_id: int | None = None,
    ) -> ProjectMemberResponse:
        emp = member.employee
        emp_company_id = emp.company_id if emp is not None else None
        return ProjectMemberResponse(
            id=member.id,
            project_id=member.project_id,
            employee_id=member.employee_id,
            name=emp.name if emp is not None else "",
            role=emp.role if emp is not None else "",
            company_id=emp_company_id,
            company_name=emp.company_name if emp is not None else "",
            is_external=(
                project_company_id is not None
                and emp_company_id is not None
                and emp_company_id != project_company_id
            ),
            added_at=member.added_at,
        )

    def _to_attachment_response(self, item: Attachment) -> AttachmentResponse:
        return AttachmentResponse(
            id=item.id,
            project_id=item.project_id,
            task_id=item.task_id,
            task_title=item.task.title if item.task is not None else None,
            uploaded_by=item.uploaded_by,
            uploader_name=item.uploader.name if item.uploader is not None else None,
            original_filename=item.original_filename,
            content_type=item.content_type,
            size_bytes=item.size_bytes,
            is_image=item.content_type.startswith("image/"),
            created_at=item.created_at,
        )

    def list_members(
        self,
        project_id: int,
        current_user: Employee,
    ) -> list[ProjectMemberResponse]:
        project = self._get_scoped_project(project_id, current_user)
        return [
            self._to_member_response(m, project.company_id)
            for m in self.member_repo.list_by_project(project.id)
        ]

    def list_bench_candidates(
        self,
        project_id: int,
        current_user: Employee,
        *,
        qualification: str | None = None,
    ) -> list[BenchCandidateResponse]:
        project = self._get_scoped_project(project_id, current_user)
        candidates = self.member_repo.list_cross_company_bench_candidates(
            project_id=project.id,
            project_company_id=project.company_id,
            qualification=qualification,
        )
        return [
            BenchCandidateResponse(
                employee_id=emp.id,
                name=emp.name,
                role=emp.role,
                company_id=emp.company_id,
                company_name=emp.company_name,
            )
            for emp in candidates
        ]

    def add_member(
        self,
        project_id: int,
        employee_id: int,
        current_user: Employee,
    ) -> ProjectMemberResponse:
        project = self._get_scoped_project(project_id, current_user)
        self._ensure_not_archived(project)

        employee = self.employee_repo.get_by_id(employee_id)
        if employee is None:
            raise NotFoundError(f"Employee with id {employee_id} not found.")
        if employee.is_admin:
            raise BusinessValidationError("Admin accounts are already project managers.")
        if not can_assign_employee_to_project(employee, project):
            if self.member_repo.count_open_tasks(employee.id) > 0:
                raise BusinessValidationError(
                    "Employee does not belong to this project's company and is not currently on the bench."
                )
        if self.member_repo.is_member(project.id, employee.id):
            raise ConflictError("Employee is already a member of this project.")

        member = ProjectMember(project_id=project.id, employee_id=employee.id)
        self.member_repo.add(member)
        self.db.commit()
        loaded = self.member_repo.get_membership(project.id, employee.id) or member
        return self._to_member_response(loaded, project.company_id)

    def remove_member(
        self,
        project_id: int,
        employee_id: int,
        current_user: Employee,
    ) -> None:
        project = self._get_scoped_project(project_id, current_user)
        self._ensure_not_archived(project)
        member = self.member_repo.get_membership(project.id, employee_id)
        if member is None:
            raise NotFoundError("Project member not found.")
        self.member_repo.delete(member)
        self.db.commit()

    def list_attachments(
        self,
        project_id: int,
        current_user: Employee,
        *,
        task_id: int | None = None,
    ) -> list[AttachmentResponse]:
        project = self._get_scoped_project(project_id, current_user)
        if task_id is not None:
            task = self.task_repo.get_by_id(task_id)
            if task is None or task.project_id != project.id:
                raise NotFoundError(f"Task with id {task_id} not found in this project.")
        items = self.repo.list_by_project(project.id, task_id=task_id)
        return [self._to_attachment_response(item) for item in items]

    def create_attachment(
        self,
        project_id: int,
        *,
        current_user: Employee,
        data: bytes,
        original_filename: str,
        content_type: str,
        ext: str,
        task_id: int | None = None,
    ) -> AttachmentResponse:
        project = self._get_scoped_project(project_id, current_user)
        self._ensure_not_archived(project)
        self._ensure_member_or_admin(project, current_user)

        if task_id is not None:
            task = self.task_repo.get_by_id(task_id)
            if task is None or task.project_id != project.id:
                raise NotFoundError(f"Task with id {task_id} not found in this project.")

        storage_key = save_upload_bytes(data, ext)
        attachment = Attachment(
            project_id=project.id,
            task_id=task_id,
            uploaded_by=current_user.id,
            original_filename=original_filename,
            storage_key=storage_key,
            content_type=content_type,
            size_bytes=len(data),
        )
        try:
            self.repo.add(attachment)
            self.db.commit()
        except Exception:
            self.db.rollback()
            delete_upload_file(storage_key)
            raise

        loaded = self.repo.get_by_id(attachment.id) or attachment
        return self._to_attachment_response(loaded)

    def get_attachment_for_download(
        self,
        attachment_id: int,
        current_user: Employee,
    ) -> Attachment:
        attachment = self.repo.get_by_id(attachment_id)
        if attachment is None:
            raise NotFoundError(f"Attachment with id {attachment_id} not found.")
        project = attachment.project
        if project is None or not can_access_project(current_user, project):
            raise NotFoundError(f"Attachment with id {attachment_id} not found.")
        # Check project membership on every download.
        self._ensure_member_or_admin(project, current_user)
        return attachment

    def delete_attachment(
        self,
        attachment_id: int,
        current_user: Employee,
    ) -> None:
        attachment = self.repo.get_by_id(attachment_id)
        if attachment is None:
            raise NotFoundError(f"Attachment with id {attachment_id} not found.")
        project = attachment.project
        if project is None or not can_access_project(current_user, project):
            raise NotFoundError(f"Attachment with id {attachment_id} not found.")
        self._ensure_not_archived(project)

        if not current_user.is_admin and attachment.uploaded_by != current_user.id:
            raise ForbiddenError("Only the uploader or an admin can delete this attachment.")

        storage_key = attachment.storage_key
        self.repo.delete(attachment)
        self.db.commit()
        delete_upload_file(storage_key)
