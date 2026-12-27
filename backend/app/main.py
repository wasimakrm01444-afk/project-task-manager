from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routes import employees, projects
from app.core.exceptions import ConflictError, NotFoundError

app = FastAPI(
    title="Project & Task Manager API",
    description="Simple API to manage employees, projects, and tasks.",
)


@app.exception_handler(NotFoundError)
async def handle_not_found(_request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": exc.message})


@app.exception_handler(ConflictError)
async def handle_conflict(_request: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": exc.message})


# All routes live under /api so the Next.js rewrite keeps the /api prefix.
app.include_router(employees.router, prefix="/api")
app.include_router(projects.router, prefix="/api")
