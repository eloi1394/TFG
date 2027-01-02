"""FastAPI application: the REST API under /api, plus the built Vue app (same origin)."""
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

import logging

from app.config import FRONTEND_DIST, PRODUCTION, SECRET, production_problems
from app.errors import AppError
from app.routers import households, task_templates, tasks, weeks
from app.schemas import UserCreate, UserRead, UserUpdate
from app.users import auth_backend, fastapi_users

# CA3 feedback: never run a real deployment with a published secret or a cookie sent over plain HTTP.
if PRODUCTION and production_problems():
    raise RuntimeError("Not safe for production: " + "; ".join(production_problems()))
if not PRODUCTION and production_problems(SECRET, True):
    logging.getLogger("uvicorn.error").warning("Using a secret published in the repository: fine on this computer, "
                                               "never for a site others can reach (see INSTALL.md, section 1)")

app = FastAPI(title="Equity tasks API", docs_url="/api/docs", openapi_url="/api/openapi.json")

API = "/api"
app.include_router(fastapi_users.get_auth_router(auth_backend), prefix=f"{API}/auth/cookie", tags=["auth"])
app.include_router(fastapi_users.get_register_router(UserRead, UserCreate), prefix=f"{API}/auth", tags=["auth"])
app.include_router(fastapi_users.get_users_router(UserRead, UserUpdate), prefix=f"{API}/users", tags=["users"])
app.include_router(households.router, prefix=API)
app.include_router(weeks.router, prefix=API)
app.include_router(tasks.router, prefix=API)
app.include_router(task_templates.router, prefix=API)


@app.exception_handler(AppError)
async def app_error_response(_request: Request, error: AppError) -> JSONResponse:
    """Errors raised by services and dependencies (app/errors.py) become {"detail": "<CODE>"}."""
    return JSONResponse({"detail": error.code}, status_code=error.status_code)


class SinglePageApp(StaticFiles):
    """Serve index.html for unknown paths, so Vue Router can handle page reloads. /api stays a real 404."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except (HTTPException, StarletteHTTPException) as error:
            # StaticFiles passes an OS path, so this is "api\x" on Windows
            if error.status_code != 404 or path.replace("\\", "/").split("/")[0] == "api":
                raise
            return await super().get_response("index.html", scope)


if FRONTEND_DIST.is_dir():
    app.mount("/", SinglePageApp(directory=FRONTEND_DIST, html=True), name="frontend")
