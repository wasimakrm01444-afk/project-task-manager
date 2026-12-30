from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.employee import Employee
from app.models.enums import IssueSeverity, IssueStatus
from app.schemas.issue import (
    IssueCommentCreate,
    IssueCreate,
    IssueDetailResponse,
    IssueResponse,
    IssueUpdate,
)
from app.services.issue_service import IssueService

router = APIRouter(
    tags=["Issues"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/projects/{project_id}/issues", response_model=list[IssueResponse])
def list_project_issues(
    project_id: int,
    status_filter: IssueStatus | None = Query(default=None, alias="status"),
    severity: IssueSeverity | None = None,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[IssueResponse]:
    return IssueService(db).list_issues(
        project_id,
        current_user,
        status=status_filter,
        severity=severity,
    )


@router.post(
    "/projects/{project_id}/issues",
    response_model=IssueDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project_issue(
    project_id: int,
    payload: IssueCreate,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IssueDetailResponse:
    return IssueService(db).create_issue(project_id, payload, current_user)


@router.get("/issues/{issue_id}", response_model=IssueDetailResponse)
def get_issue(
    issue_id: int,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IssueDetailResponse:
    return IssueService(db).get_issue(issue_id, current_user)


@router.patch("/issues/{issue_id}", response_model=IssueDetailResponse)
def update_issue(
    issue_id: int,
    payload: IssueUpdate,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IssueDetailResponse:
    return IssueService(db).update_issue(issue_id, payload, current_user)


@router.post("/issues/{issue_id}/reopen", response_model=IssueDetailResponse)
def reopen_issue(
    issue_id: int,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IssueDetailResponse:
    return IssueService(db).reopen_issue(issue_id, current_user)


@router.post(
    "/issues/{issue_id}/comments",
    response_model=IssueDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_issue_comment(
    issue_id: int,
    payload: IssueCommentCreate,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IssueDetailResponse:
    return IssueService(db).add_comment(issue_id, payload, current_user)
