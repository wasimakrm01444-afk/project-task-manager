from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routes import auth, dashboard, employees, projects, tasks
from app.core.exceptions import (
    BusinessValidationError,
    ConflictError,
    NotFoundError,
    UnauthorizedError,
)

app = FastAPI(
    title="Project & Task Manager API",
    description="Simple API to manage employees, projects, and tasks.",
)


@app.exception_handler(UnauthorizedError)
async def handle_unauthorized(_request: Request, exc: UnauthorizedError) -> JSONResponse:
    return JSONResponse(status_code=401, content={"detail": exc.message})


@app.exception_handler(NotFoundError)
async def handle_not_found(_request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": exc.message})


@app.exception_handler(ConflictError)
async def handle_conflict(_request: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": exc.message})


@app.exception_handler(BusinessValidationError)
async def handle_business_validation(
    _request: Request,
    exc: BusinessValidationError,
) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": exc.message})


# All routes live under /api so the Next.js rewrite keeps the /api prefix.
app.include_router(auth.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(employees.router, prefix="/api")
app.include_router(projects.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")
