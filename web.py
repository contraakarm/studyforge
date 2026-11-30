"""Online entry point (Render, etc.): uvicorn web:app --host 0.0.0.0 --port $PORT

Needs DATABASE_URL (Postgres, e.g. Neon free tier). Accounts, courses and progress live there;
the server's own disk is treated as throw-away.
"""
import os

os.environ.setdefault("STUDYFORGE_WEB", "1")
os.environ.setdefault("STUDYFORGE_EXPORTS", "/tmp/studyforge-exports")

from backend.api import create_app  # noqa: E402

app = create_app()
