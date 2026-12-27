class AppError(Exception):
    """Base class for application errors returned by services."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class NotFoundError(AppError):
    """Raised when a requested record does not exist (maps to HTTP 404)."""


class ConflictError(AppError):
    """Raised when a request conflicts with existing data (maps to HTTP 409)."""


class BusinessValidationError(AppError):
    """Raised when a business rule check fails (maps to HTTP 422)."""
