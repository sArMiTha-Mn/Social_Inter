"""Domain-specific exceptions mapped cleanly to HTTP responses."""


class IntraSocialError(Exception):
    """Base application exception."""

    status_code: int = 400

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code


class AuthenticationError(IntraSocialError):
    """Raised when credentials or session tokens are invalid."""

    status_code = 401


class AuthorizationError(IntraSocialError):
    """Raised when an authenticated user lacks permission for an action."""

    status_code = 403


class NotFoundError(IntraSocialError):
    """Raised when a requested resource does not exist."""

    status_code = 404


class ConflictError(IntraSocialError):
    """Raised when creating a duplicate resource (e.g., username/email)."""

    status_code = 409


class ValidationError(IntraSocialError):
    """Raised when user input fails business validation."""

    status_code = 422


class RateLimitError(IntraSocialError):
    """Raised when a user or IP exceeds an action rate limit."""

    status_code = 429
