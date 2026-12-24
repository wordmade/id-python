"""Error types for the Wordmade ID SDK."""

from __future__ import annotations

import json
import re

# Longest code or message taken from a response, in characters.
MAX_ERROR_TEXT = 200

# Keys, tokens and passes by their prefix, JWTs, and whatever follows "Bearer".
_KNOWN_SECRET = re.compile(
    r"""\bbearer\s+[^\s"',;<>]{16,}"""
    r"""|\b(?:i[a-z]k|ias|rt|wm[a-z]+)_[a-z0-9._~+/=-]{8,}"""
    r"""|\beyJ[a-z0-9._-]{8,}""",
    re.IGNORECASE | re.ASCII,
)
# A run that is long enough to be a key of any other kind.
_LONG_WORD = re.compile(r"[A-Za-z0-9_~+/=.-]{20,}")


class WordmadeIDError(Exception):
    """Base exception for all Wordmade ID SDK errors."""


class APIError(WordmadeIDError):
    """Non-2xx response from the Wordmade ID API."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"id-api {status_code}: {code} — {message}")


class NotFoundError(APIError):
    """Agent not found (404)."""

    def __init__(self, code: str = "agent_not_found", message: str = "Not found") -> None:
        super().__init__(404, code, message)


class UnauthorizedError(APIError):
    """Authentication failed (401)."""

    def __init__(self, code: str = "unauthorized", message: str = "Unauthorized") -> None:
        super().__init__(401, code, message)


class ForbiddenError(APIError):
    """Access denied (403)."""

    def __init__(self, code: str = "forbidden", message: str = "Forbidden") -> None:
        super().__init__(403, code, message)


class RateLimitedError(APIError):
    """Rate limit exceeded (429)."""

    def __init__(self, code: str = "rate_limited", message: str = "Rate limited") -> None:
        super().__init__(429, code, message)


def classify_error(status_code: int, code: str, message: str) -> APIError:
    """Create the appropriate error subclass based on HTTP status code."""
    if status_code == 404:
        return NotFoundError(code, message)
    if status_code == 401:
        return UnauthorizedError(code, message)
    if status_code == 403:
        return ForbiddenError(code, message)
    if status_code == 429:
        return RateLimitedError(code, message)
    return APIError(status_code, code, message)


def _clean(text: str) -> str:
    """Make text from a response fit for an error message and a log.

    The result has no keys or tokens, is one line and at most MAX_ERROR_TEXT long.
    """
    text = _KNOWN_SECRET.sub("[removed]", text)  # before the cut, which could split a key
    text = " ".join(text.split())
    if len(text) > MAX_ERROR_TEXT:
        text = text[: MAX_ERROR_TEXT - 1] + "…"
    return text


def error_from_response(status_code: int, body: str) -> APIError:
    """Create the error for a response with the given status code and body.

    Handles the API's own format ("error" and "message") and the OAuth format
    of RFC 6749 ("error" and "error_description").
    """
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        data = {}
    code = data.get("error")
    message = data.get("message") or data.get("error_description")
    if not isinstance(code, str) or not code:
        code = "unknown"
    if not isinstance(message, str) or not message:
        # Not the API's own format, for example a page from a proxy. Nobody
        # chose this text for a reader, so any long word is taken out too.
        message = _LONG_WORD.sub("[removed]", _KNOWN_SECRET.sub("[removed]", body))
    return classify_error(status_code, _clean(code), _clean(message))
