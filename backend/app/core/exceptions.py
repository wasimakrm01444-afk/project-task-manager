class AppError(Exception):
    """Base class for application errors returned by services."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class UnauthorizedError(AppError):
    """Raised when authentication fails or is missing (maps to HTTP 401)."""


class ForbiddenError(AppError):
    """Raised when an authenticated user lacks permission (maps to HTTP 403)."""


class NotFoundError(AppError):
    """Raised when a requested record does not exist (maps to HTTP 404)."""


class ConflictError(AppError):
    """Raised when a request conflicts with existing data (maps to HTTP 409)."""


class BusinessValidationError(AppError):
    """Raised when a business rule check fails (maps to HTTP 422)."""


class ServiceUnavailableError(AppError):
    """Raised when an optional external service is not configured (maps to HTTP 503)."""


class EmailDeliveryError(AppError):
    """Raised when sending an email fails (maps to HTTP 502)."""


class PayloadTooLargeError(AppError):
    """Raised when an uploaded file exceeds the size limit (maps to HTTP 413)."""
