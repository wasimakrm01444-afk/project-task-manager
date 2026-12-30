from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.employee import Employee
from app.models.enums import TaskStatus
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.task import Task
from app.repositories.base import BaseRepository


class ProjectMemberRepository(BaseRepository[ProjectMember]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, ProjectMember)

    def get_membership(self, project_id: int, employee_id: int) -> ProjectMember | None:
        stmt = (
            select(ProjectMember)
            .options(joinedload(ProjectMember.employee).joinedload(Employee.company))
            .where(
                ProjectMember.project_id == project_id,
                ProjectMember.employee_id == employee_id,
            )
        )
        return self.db.scalar(stmt)

    def is_member(self, project_id: int, employee_id: int) -> bool:
        stmt = select(ProjectMember.id).where(
            ProjectMember.project_id == project_id,
            ProjectMember.employee_id == employee_id,
        )
        return self.db.scalar(stmt) is not None

    def ensure_member(self, project_id: int, employee_id: int) -> ProjectMember:
        existing = self.get_membership(project_id, employee_id)
        if existing is not None:
            return existing
        member = ProjectMember(project_id=project_id, employee_id=employee_id)
        self.db.add(member)
        self.db.flush()
        return member

    def list_by_project(self, project_id: int) -> list[ProjectMember]:
        stmt = (
            select(ProjectMember)
            .options(joinedload(ProjectMember.employee).joinedload(Employee.company))
            .where(ProjectMember.project_id == project_id)
            .order_by(ProjectMember.added_at.asc(), ProjectMember.id.asc())
        )
        return list(self.db.scalars(stmt).all())

    def count_open_tasks(self, employee_id: int) -> int:
        stmt = (
            select(func.count(Task.id))
            .join(Project, Project.id == Task.project_id)
            .where(
                Task.assigned_to == employee_id,
                Task.status != TaskStatus.COMPLETED,
                Project.archived_at.is_(None),
            )
        )
        return int(self.db.scalar(stmt) or 0)

    def list_cross_company_bench_candidates(
        self,
        *,
        project_id: int,
        project_company_id: int,
        qualification: str | None = None,
    ) -> list[Employee]:
        has_open_task = exists(
            select(Task.id)
            .join(Project, Project.id == Task.project_id)
            .where(
                Task.assigned_to == Employee.id,
                Task.status != TaskStatus.COMPLETED,
                Project.archived_at.is_(None),
            )
        )
        already_member = exists(
            select(ProjectMember.id).where(
                ProjectMember.project_id == project_id,
                ProjectMember.employee_id == Employee.id,
            )
        )
        stmt = (
            select(Employee)
            .options(joinedload(Employee.company))
            .where(
                Employee.is_admin.is_(False),
                Employee.company_id != project_company_id,
                ~has_open_task,
                ~already_member,
            )
            .order_by(Employee.role.asc(), Employee.name.asc())
        )
        if qualification and qualification.strip():
            escaped = (
                qualification.strip()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            stmt = stmt.where(Employee.role.ilike(f"%{escaped}%", escape="\\"))
        return list(self.db.scalars(stmt).all())
