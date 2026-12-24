"""Errors raised by the SDK. Every one carries the HTTP status, the platform's message and, when the
platform sent one, a machine-readable code, so callers can branch without parsing text."""
from typing import Any, Optional


class DatalierError(Exception):
    def __init__(self, message: str, status: Optional[int] = None, code: Optional[str] = None,
                 detail: Any = None, method: str = "", path: str = ""):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.detail = detail
        self.method = method
        self.path = path

    def __str__(self):
        head = f"{self.status} " if self.status else ""
        where = f" ({self.method} {self.path})" if self.path else ""
        return f"{head}{self.message}{where}"


class ConnectionFailed(DatalierError):
    """The platform could not be reached (network, DNS, timeout)."""


class AuthenticationError(DatalierError):
    """401: the API key is missing, wrong, expired or revoked."""


class PermissionDeniedError(DatalierError):
    """403: the key lacks a scope, or the action is one only a signed-in person may take (billing changes,
    approvals, keys, members, account settings). Those are never available to API keys."""


class NotFoundError(DatalierError):
    """404: the dataset, model, run or other object does not exist, or is not in your workspace."""


class ConflictError(DatalierError):
    """409: the object is in a state that does not allow this (already running, already approved, locked)."""


class ValidationError(DatalierError):
    """400/422: the request was understood but a value is missing or not allowed."""


class InsufficientCreditsError(DatalierError):
    """402: the operation costs more credits than the workspace has or than a spend cap allows."""


class RateLimitError(DatalierError):
    """429: too many requests. `retry_after` is the number of seconds the platform asked you to wait."""

    def __init__(self, *a, retry_after: Optional[float] = None, **k):
        super().__init__(*a, **k)
        self.retry_after = retry_after


class ServerError(DatalierError):
    """5xx: the platform failed. Retried automatically for safe requests before this is raised."""


class WaitTimeout(DatalierError):
    """wait() stopped because the time limit passed. The run keeps going on the platform."""


def from_response(status: int, body: Any, method: str, path: str, retry_after: Optional[float] = None) -> DatalierError:
    detail = body.get("detail", body) if isinstance(body, dict) else body
    code = None
    if isinstance(detail, dict):
        code = detail.get("code") or detail.get("error")
        message = detail.get("message") or detail.get("detail") or str(detail)
    elif isinstance(detail, list):
        message = "; ".join(str(x.get("msg", x)) if isinstance(x, dict) else str(x) for x in detail)
    else:
        message = str(detail) if detail not in (None, "") else f"HTTP {status}"
    kw = dict(status=status, code=code, detail=detail, method=method, path=path)
    if status == 401:
        return AuthenticationError(message, **kw)
    if status == 402:
        return InsufficientCreditsError(message, **kw)
    if status == 403:
        return PermissionDeniedError(message, **kw)
    if status == 404:
        return NotFoundError(message, **kw)
    if status == 409:
        return ConflictError(message, **kw)
    if status in (400, 422):
        return ValidationError(message, **kw)
    if status == 429:
        return RateLimitError(message, retry_after=retry_after, **kw)
    if status >= 500:
        return ServerError(message, **kw)
    return DatalierError(message, **kw)
