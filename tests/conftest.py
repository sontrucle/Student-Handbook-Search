import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "handbook"))
sys.path.insert(0, str(ROOT / "services" / "api"))

from handbook import db  # noqa: E402
from handbook.ingest import build_index, load_markdown  # noqa: E402


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("index") / "handbooks.db"
    build_index(path, [load_markdown(p) for p in sorted((ROOT / "data" / "handbooks").glob("*.md"))])
    return path


@pytest.fixture()
def conn(db_path):
    c = db.connect(db_path)
    yield c
    c.close()
