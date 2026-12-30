from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routes import (
    attachments,
    auth,
    companies,
    dashboard,
    employees,
    issues,
    notifications,
    progress,
    projects,
    search,
    tasks,
    views,
)
from app.core.exceptions import (
    BusinessValidationError,
    ConflictError,
    EmailDeliveryError,
    ForbiddenError,
    NotFoundError,
    PayloadTooLargeError,
    ServiceUnavailableError,
    UnauthorizedError,
)

app = FastAPI(
    title="Project & Task Manager API",
    description="Simple API to manage employees, projects, and tasks.",
)


@app.exception_handler(UnauthorizedError)
async def handle_unauthorized(_request: Request, exc: UnauthorizedError) -> JSONResponse:
    return JSONResponse(status_code=401, content={"detail": exc.message})


@app.exception_handler(ForbiddenError)
async def handle_forbidden(_request: Request, exc: ForbiddenError) -> JSONResponse:
    return JSONResponse(status_code=403, content={"detail": exc.message})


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


@app.exception_handler(EmailDeliveryError)
async def handle_email_delivery_error(
    _request: Request,
    exc: EmailDeliveryError,
) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": exc.message})


@app.exception_handler(ServiceUnavailableError)
async def handle_service_unavailable(
    _request: Request,
    exc: ServiceUnavailableError,
) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": exc.message})


@app.exception_handler(PayloadTooLargeError)
async def handle_payload_too_large(
    _request: Request,
    exc: PayloadTooLargeError,
) -> JSONResponse:
    return JSONResponse(status_code=413, content={"detail": exc.message})


# All routes live under /api so the Next.js rewrite keeps the /api prefix.
app.include_router(auth.router, prefix="/api")
app.include_router(companies.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(notifications.router, prefix="/api")
app.include_router(progress.router, prefix="/api")
app.include_router(employees.router, prefix="/api")
app.include_router(projects.router, prefix="/api")
app.include_router(attachments.router, prefix="/api")
app.include_router(issues.router, prefix="/api")
app.include_router(search.router, prefix="/api")
app.include_router(views.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")
