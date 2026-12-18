"""BM25 retrieval over the SQLite FTS5 index."""

from __future__ import annotations

import math
import sqlite3
from dataclasses import asdict, dataclass

from .text import content_terms, expand

HEADING_WEIGHT = 3.0
TEXT_WEIGHT = 1.0


@dataclass
class Passage:
    id: int
    doc_slug: str
    doc_title: str
    section: str
    heading: str
    anchor: str
    text: str
    snippet: str
    score: float
    source_url: str | None = None

    @property
    def label(self) -> str:
        if self.section and self.section != self.heading:
            return f"{self.section} › {self.heading}"
        return self.heading

    def to_dict(self) -> dict:
        d = asdict(self)
        d["label"] = self.label
        d["url"] = self.url
        return d

    @property
    def url(self) -> str:
        if self.source_url:
            return f"{self.source_url}#{self.anchor}"
        return f"/read/{self.doc_slug}#{self.anchor}"


def fts_query(terms: list[str]) -> str:
    """OR together quoted terms, so FTS never sees user-supplied syntax.

    Terms of four letters or more are prefix-matched ("exam" finds "examination");
    shorter ones are not, or "re" from "re-sit" would match "report" and "repairs".
    """
    safe = [t.replace('"', "") for t in terms]
    return " OR ".join(f'"{t}"*' if len(t) >= 4 else f'"{t}"' for t in safe if t)


def search(
    conn: sqlite3.Connection,
    query: str,
    *,
    handbook: str | None = None,
    limit: int = 8,
) -> list[Passage]:
    terms = expand(content_terms(query))
    if not terms:
        return []
    sql = f"""
        SELECT c.id, d.slug, d.title, d.source_url, c.section, c.heading, c.anchor, c.text,
               snippet(chunks_fts, 1, '[[', ']]', ' … ', 28) AS snippet,
               -bm25(chunks_fts, {HEADING_WEIGHT}, {TEXT_WEIGHT}) AS score
        FROM chunks_fts
        JOIN chunks c ON c.id = chunks_fts.rowid
        JOIN documents d ON d.id = c.doc_id
        WHERE chunks_fts MATCH ? {"AND d.slug = ?" if handbook else ""}
        ORDER BY score DESC
        LIMIT ?
    """
    params: list = [fts_query(terms)]
    if handbook:
        params.append(handbook)
    params.append(limit)
    rows = conn.execute(sql, params).fetchall()
    return [
        Passage(
            id=r["id"], doc_slug=r["slug"], doc_title=r["title"], source_url=r["source_url"],
            section=r["section"], heading=r["heading"], anchor=r["anchor"], text=r["text"],
            snippet=r["snippet"], score=round(float(r["score"]), 4),
        )
        for r in rows
    ]


class IdfTable:
    """Inverse document frequency per query term, computed against the chunk index."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.n = max(1, conn.execute("SELECT count(*) FROM chunks").fetchone()[0])
        self._cache: dict[str, float] = {}

    def df(self, term: str) -> int:
        # Short terms are matched exactly: as a prefix, "car" would also count "care".
        term = term.replace('"', "")
        if not term:
            return 0
        q = f'"{term}"' if len(term) <= 4 else f'"{term}"*'
        return self.conn.execute(
            "SELECT count(*) FROM chunks_fts WHERE chunks_fts MATCH ?", (q,)
        ).fetchone()[0]

    def idf(self, term: str) -> float:
        if term not in self._cache:
            df = self.df(term)
            # Unknown terms get the maximum weight: they are the strongest sign
            # that the handbooks do not cover the question.
            self._cache[term] = math.log((self.n + 1) / (df + 0.5)) if df else math.log(self.n + 1) + 1.0
        return self._cache[term]
