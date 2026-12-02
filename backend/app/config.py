"""Settings read from the environment, with development defaults."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

DATABASE_URL = os.environ.get("TFG_DATABASE_URL", f"sqlite+aiosqlite:///{BACKEND_DIR / 'dev.db'}")

# Must be set to a long random value in any real deployment.
SECRET = os.environ.get("TFG_SECRET", "dev-only-secret-do-not-use-in-production-0123456789")

# True in production (HTTPS). False locally, because the dev server uses plain HTTP.
COOKIE_SECURE = os.environ.get("TFG_COOKIE_SECURE", "false").lower() == "true"

FRONTEND_DIST = BACKEND_DIR.parent / "frontend" / "dist"

# CP-SAT parallel workers. 8 is what the 10 s limit was validated with (CA2 section 2.5.3); fewer use less memory.
SOLVER_WORKERS = int(os.environ.get("TFG_SOLVER_WORKERS", "8"))
