from pydantic import BaseModel


class SearchProjectItem(BaseModel):
    id: int
    name: str
    is_archived: bool = False


class SearchTaskItem(BaseModel):
    id: int
    project_id: int
    project_name: str
    title: str
    status: str


class SearchIssueItem(BaseModel):
    id: int
    project_id: int
    project_name: str
    title: str
    status: str
    severity: str


class SearchResponse(BaseModel):
    query: str
    projects: list[SearchProjectItem] = []
    tasks: list[SearchTaskItem] = []
    issues: list[SearchIssueItem] = []
