"""HTTP API for Student Handbook Search."""

from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from handbook import __version__, db
from handbook.draft import make_drafter
from handbook.pipeline import ask as run_ask
from handbook.search import search as run_search

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("api")

DB_PATH = Path(os.getenv("DATABASE_PATH", "data/handbooks.db"))

app = FastAPI(
    title="Student Handbook Search API",
    version=__version__,
    description="Search public student handbooks and get answers that cite their sources, or an honest decline.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

drafter = make_drafter()
log.info("answer mode: %s", drafter.mode)

SUGGESTIONS = [
    "How do I appeal a grade?",
    "What happens if I'm sick on exam day?",
    "Can I keep a pet in student housing?",
    "How many times can I retake an exam?",
    "Can I use ChatGPT for my assignments?",
    "How many hours can international students work?",
    "When is the deadline?",
    "What is the parking fee on campus?",
]


def get_conn() -> Iterator:
    if not DB_PATH.exists():
        raise HTTPException(503, "The handbook index has not been built yet. Run the ingest service.")
    conn = db.connect(DB_PATH)
    try:
        yield conn
    finally:
        conn.close()


class AskRequest(BaseModel):
    question: str = Field(..., max_length=2000, examples=["How do I appeal a grade?"])
    handbook: str | None = Field(None, description="Limit the answer to one handbook (slug).")


class FeedbackRequest(BaseModel):
    question_id: int
    helpful: bool
    comment: str | None = Field(None, max_length=1000)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "index": DB_PATH.exists(), "mode": drafter.mode}


@app.get("/api/stats")
def stats(conn=Depends(get_conn)) -> dict:
    q = conn.execute(
        "SELECT status, count(*) AS n FROM questions GROUP BY status"
    ).fetchall()
    return {
        "handbooks": conn.execute("SELECT count(*) FROM documents").fetchone()[0],
        "sections": conn.execute("SELECT count(*) FROM chunks").fetchone()[0],
        "questions": {r["status"]: r["n"] for r in q},
        "mode": drafter.mode,
        "model": getattr(drafter, "model", None),
        "version": __version__,
    }


@app.get("/api/handbooks")
def handbooks(conn=Depends(get_conn)) -> list[dict]:
    rows = conn.execute(
        """SELECT d.slug, d.title, d.institution, d.audience, d.source_url, d.updated,
                  count(c.id) AS sections
           FROM documents d LEFT JOIN chunks c ON c.doc_id = d.id
           GROUP BY d.id ORDER BY d.title"""
    ).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/handbooks/{slug}")
def handbook(slug: str, conn=Depends(get_conn)) -> dict:
    doc = conn.execute("SELECT * FROM documents WHERE slug = ?", (slug,)).fetchone()
    if not doc:
        raise HTTPException(404, "Handbook not found")
    sections = conn.execute(
        "SELECT id, section, heading, anchor, text FROM chunks WHERE doc_id = ? ORDER BY ordinal",
        (doc["id"],),
    ).fetchall()
    d = dict(doc)
    d.pop("body", None)
    d["sections"] = [dict(s) for s in sections]
    return d


@app.get("/api/search")
def search(
    q: str = Query(..., min_length=1, max_length=500),
    handbook: str | None = None,
    limit: int = Query(10, ge=1, le=50),
    conn=Depends(get_conn),
) -> dict:
    results = run_search(conn, q, handbook=handbook, limit=limit)
    return {"query": q, "results": [p.to_dict() for p in results]}


@app.post("/api/ask")
def ask(req: AskRequest, conn=Depends(get_conn)) -> dict:
    result = run_ask(conn, req.question, handbook=req.handbook or None, drafter=drafter)
    reason = (result.get("reason") or {}).get("code")
    cur = conn.execute(
        "INSERT INTO questions (question, handbook, status, reason, mode, latency_ms) VALUES (?, ?, ?, ?, ?, ?)",
        (req.question[:2000], req.handbook, result["status"], reason, result.get("mode"), result["latency_ms"]),
    )
    conn.commit()
    result["id"] = cur.lastrowid
    log.info("ask status=%s reason=%s mode=%s %dms", result["status"], reason, result.get("mode"), result["latency_ms"])
    return result


@app.post("/api/feedback", status_code=201)
def feedback(req: FeedbackRequest, conn=Depends(get_conn)) -> dict:
    if not conn.execute("SELECT 1 FROM questions WHERE id = ?", (req.question_id,)).fetchone():
        raise HTTPException(404, "Unknown question")
    conn.execute(
        "INSERT INTO feedback (question_id, helpful, comment) VALUES (?, ?, ?)",
        (req.question_id, int(req.helpful), req.comment),
    )
    conn.commit()
    return {"ok": True}


@app.get("/api/suggestions")
def suggestions() -> list[str]:
    return SUGGESTIONS
