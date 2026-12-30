from sqlalchemy.orm import Session

from app.core.permissions import resolve_company_scope
from app.models.employee import Employee
from app.repositories.search_repository import SearchRepository
from app.schemas.search import (
    SearchIssueItem,
    SearchProjectItem,
    SearchResponse,
    SearchTaskItem,
)


class SearchService:
    def __init__(self, db: Session) -> None:
        self.repo = SearchRepository(db)

    def search(self, query: str, current_user: Employee) -> SearchResponse:
        cleaned = query.strip()
        if not cleaned:
            return SearchResponse(query="")

        scoped_company_id = resolve_company_scope(current_user, None)
        pattern = self.repo.build_pattern(cleaned)

        projects = self.repo.search_projects(pattern, company_id=scoped_company_id)
        tasks = self.repo.search_tasks(pattern, company_id=scoped_company_id)
        issues = self.repo.search_issues(pattern, company_id=scoped_company_id)

        return SearchResponse(
            query=cleaned,
            projects=[
                SearchProjectItem(
                    id=p.id,
                    name=p.name,
                    is_archived=p.archived_at is not None,
                )
                for p in projects
            ],
            tasks=[
                SearchTaskItem(
                    id=t.id,
                    project_id=t.project_id,
                    project_name=pname,
                    title=t.title,
                    status=t.status.value,
                )
                for t, pname in tasks
            ],
            issues=[
                SearchIssueItem(
                    id=i.id,
                    project_id=i.project_id,
                    project_name=pname,
                    title=i.title,
                    status=i.status.value,
                    severity=i.severity.value,
                )
                for i, pname in issues
            ],
        )
