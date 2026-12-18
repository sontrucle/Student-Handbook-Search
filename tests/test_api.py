import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(db_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setenv("LLM_MODE", "off")
    import app.main as main

    importlib.reload(main)
    return TestClient(main.app)


def test_health_and_stats(client):
    assert client.get("/api/health").json()["status"] == "ok"
    stats = client.get("/api/stats").json()
    assert stats["handbooks"] == 3 and stats["mode"] == "extractive"


def test_ask_logs_question_and_accepts_feedback(client):
    r = client.post("/api/ask", json={"question": "Can I keep a pet in student housing?"}).json()
    assert r["status"] == "answered" and r["id"]
    assert client.post("/api/feedback", json={"question_id": r["id"], "helpful": True}).status_code == 201
    assert client.post("/api/feedback", json={"question_id": 10**9, "helpful": True}).status_code == 404


def test_handbook_reader_and_search(client):
    books = client.get("/api/handbooks").json()
    assert {b["slug"] for b in books} == {"academic-regulations", "student-housing", "international-students"}
    doc = client.get("/api/handbooks/student-housing").json()
    assert any(s["heading"] == "Pets" for s in doc["sections"])
    assert client.get("/api/handbooks/nope").status_code == 404
    hits = client.get("/api/search", params={"q": "re-sit"}).json()["results"]
    assert hits[0]["heading"] == "Re-sit examinations"
