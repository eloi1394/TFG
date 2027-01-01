"""Settings read from the environment, with development defaults."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

DATABASE_URL = os.environ.get("TFG_DATABASE_URL", f"sqlite+aiosqlite:///{BACKEND_DIR / 'dev.db'}")

# Must be set to a long random value in any real deployment.
DEV_SECRET = "dev-only-secret-do-not-use-in-production-0123456789"
SECRET = os.environ.get("TFG_SECRET", DEV_SECRET)

# True in production (HTTPS). False locally, because the dev server uses plain HTTP.
COOKIE_SECURE = os.environ.get("TFG_COOKIE_SECURE", "false").lower() == "true"

# CA3 feedback: a real deployment says so with TFG_PRODUCTION=true, and then the app refuses to start unless it
# has its own secret and a secure cookie (HTTPS), and the demo households (publicly known accounts) can't be added.
PRODUCTION = os.environ.get("TFG_PRODUCTION", "false").lower() == "true"
# the secrets that ship in this repository (this file and docker-compose.yml): never valid in production
PUBLIC_SECRETS = {DEV_SECRET, "local-demo-secret-not-for-real-use-0123456789"}


def production_problems(secret: str = SECRET, cookie_secure: bool = COOKIE_SECURE) -> list[str]:
    """What stops these settings from being used in production (empty if nothing)."""
    problems = []
    if secret in PUBLIC_SECRETS:
        problems.append("TFG_SECRET is one of the secrets published in the repository: set your own")
    elif len(secret) < 32:
        problems.append("TFG_SECRET is too short: use at least 32 random characters")
    if not cookie_secure:
        problems.append("TFG_COOKIE_SECURE must be true (the site is served over HTTPS)")
    return problems

FRONTEND_DIST = BACKEND_DIR.parent / "frontend" / "dist"

# CP-SAT parallel workers. 8 is what the 10 s limit was validated with (CA2 section 2.5.3); fewer use less memory.
SOLVER_WORKERS = int(os.environ.get("TFG_SOLVER_WORKERS", "8"))
