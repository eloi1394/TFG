"""Errors raised by the services, turned into HTTP responses in one place (app/main.py).

The response body is {"detail": "<CODE>"}, the same format as FastAPI-Users' errors (e.g. LOGIN_BAD_CREDENTIALS),
so the frontend maps every code to a sentence in one table (frontend/src/api.js).
"""


class AppError(Exception):
    status_code = 400

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class Forbidden(AppError):
    """The user may not do this: not in a household, or not an admin (403)."""
    status_code = 403


class NotFound(AppError):
    """Doesn't exist, or belongs to another household (404). Both look the same, so other households'
    ids can't be discovered (NF1)."""
    status_code = 404


class RuleViolation(AppError):
    """A business rule of section 2.3.4 was broken, e.g. editing a week that isn't a draft (409)."""
    status_code = 409
