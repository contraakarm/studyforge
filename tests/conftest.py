import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


PG_ADMIN_URL = os.environ.get("SF_TEST_PG")  # e.g. postgresql://postgres@/postgres?host=/tmp&port=5433


def _fresh_db_url():
    """A brand-new empty Postgres database per test when SF_TEST_PG is set, else None (SQLite)."""
    if not PG_ADMIN_URL:
        return None
    import uuid
    import psycopg
    name = "sf_test_" + uuid.uuid4().hex[:10]
    with psycopg.connect(PG_ADMIN_URL, autocommit=True) as c:
        c.execute(f"CREATE DATABASE {name}")
    from psycopg.conninfo import conninfo_to_dict, make_conninfo
    info = conninfo_to_dict(PG_ADMIN_URL)
    info["dbname"] = name
    return "postgresql://?" + "&".join(f"{k}={v}" for k, v in info.items())


def make_app(tmp_path, fname):
    from backend.api import create_app
    url = _fresh_db_url()
    return create_app(None, db_url=url) if url else create_app(tmp_path / fname)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDYFORGE_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("STUDYFORGE_EXPORTS", str(tmp_path / "exports"))
    from fastapi.testclient import TestClient
    app = make_app(tmp_path, "test.sqlite3")
    with TestClient(app) as c:
        r = c.post("/api/auth/setup", json={"username": "admin", "password": "admin-pass-1"})
        assert r.status_code == 200, r.text
        yield c
    app.state.db.close()


@pytest.fixture(scope="session")
def sample_pdfs():
    from tools.make_sample_pdfs import make
    from sample_data.content import SAMPLES
    out = ROOT / "sample_data" / "pdfs"
    out.mkdir(parents=True, exist_ok=True)
    paths = [out / "Physics1_Vectors_and_Kinematics.pdf", out / "GenChem1_Stoichiometry.pdf"]
    for s, p in zip(SAMPLES, paths):
        if not p.exists():
            make(s, p)
    return paths


@pytest.fixture()
def raw_client(tmp_path, monkeypatch):
    """Fresh app with no accounts and no login."""
    monkeypatch.setenv("STUDYFORGE_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("STUDYFORGE_EXPORTS", str(tmp_path / "exports"))
    from fastapi.testclient import TestClient
    app = make_app(tmp_path, "raw.sqlite3")
    with TestClient(app) as c:
        yield c
    app.state.db.close()
