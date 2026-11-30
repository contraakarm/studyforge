"""Paths and settings. Works both from source and inside a PyInstaller .app bundle."""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "StudyForge"


def resource_dir() -> Path:
    """Folder that holds bundled read-only files (static/, sample_data/)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    """Writable folder for the SQLite DB, uploads and exports."""
    override = os.environ.get("STUDYFORGE_DATA")
    if override:
        p = Path(override)
    elif sys.platform == "darwin":
        p = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        p = Path.home() / ".studyforge"
    p.mkdir(parents=True, exist_ok=True)
    return p


def export_dir() -> Path:
    override = os.environ.get("STUDYFORGE_EXPORTS")
    p = Path(override) if override else (Path.home() / "Documents" / APP_NAME / "Exports")
    try:
        p.mkdir(parents=True, exist_ok=True)
    except OSError:
        p = data_dir() / "exports"
        p.mkdir(parents=True, exist_ok=True)
    return p


STATIC_DIR = resource_dir() / "static"
SAMPLE_DIR = resource_dir() / "sample_data"


def db_path() -> Path:
    return data_dir() / "studyforge.sqlite3"


def uploads_dir() -> Path:
    p = data_dir() / "uploads"
    p.mkdir(parents=True, exist_ok=True)
    return p


def database_url() -> str:
    """Postgres URL for the online version (Neon etc.). Empty → local SQLite."""
    return os.environ.get("DATABASE_URL", "").strip()


def web_mode() -> bool:
    """True when running as the shared online web app (multi-user, no macOS helpers)."""
    return os.environ.get("STUDYFORGE_WEB", "").strip() in ("1", "true", "yes") or bool(database_url())
