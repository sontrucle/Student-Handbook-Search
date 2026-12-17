"""Turn handbooks (Markdown with front matter, or public HTML pages) into section chunks."""

from __future__ import annotations

import re
import sqlite3
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

import yaml

from . import db
from .text import slugify

MAX_CHUNK_CHARS = 1400
HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*#*\s*$")


@dataclass
class Chunk:
    section: str
    heading: str
    anchor: str
    text: str


@dataclass
class Handbook:
    slug: str
    title: str
    body: str
    institution: str | None = None
    audience: str | None = None
    source_url: str | None = None
    updated: str | None = None
    chunks: list[Chunk] = field(default_factory=list)


def parse_front_matter(raw: str) -> tuple[dict, str]:
    if raw.startswith("---"):
        end = raw.find("\n---", 3)
        if end != -1:
            meta = yaml.safe_load(raw[3:end]) or {}
            return meta, raw[end + 4 :].lstrip("\n")
    return {}, raw


def split_sections(markdown: str) -> list[Chunk]:
    """Split on headings. Each chunk keeps its parent (##) section for context."""
    chunks: list[Chunk] = []
    section, heading, buf = "", "", []

    def flush() -> None:
        text = "\n".join(buf).strip()
        if not text:
            return
        for piece in _split_long(text):
            chunks.append(Chunk(section or heading, heading or section, slugify(heading or section), piece))

    for line in markdown.splitlines():
        m = HEADING_RE.match(line)
        if m:
            flush()
            buf = []
            level, title = len(m.group(1)), m.group(2).strip()
            if level == 1:
                section, heading = "Overview", "Overview"
            elif level == 2:
                section, heading = title, title
            else:
                heading = title
            continue
        buf.append(line)
    flush()
    return chunks


def _split_long(text: str) -> list[str]:
    if len(text) <= MAX_CHUNK_CHARS:
        return [text]
    out, cur = [], ""
    for para in re.split(r"\n\s*\n", text):
        if cur and len(cur) + len(para) > MAX_CHUNK_CHARS:
            out.append(cur.strip())
            cur = ""
        cur += para + "\n\n"
    if cur.strip():
        out.append(cur.strip())
    return out


def load_markdown(path: Path) -> Handbook:
    meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
    slug = str(meta.get("slug") or slugify(path.stem))
    return Handbook(
        slug=slug,
        title=str(meta.get("title") or path.stem.replace("-", " ").title()),
        institution=meta.get("institution"),
        audience=meta.get("audience"),
        source_url=meta.get("source_url"),
        updated=str(meta["updated"]) if meta.get("updated") else None,
        body=body,
        chunks=split_sections(body),
    )


class _HTMLToMarkdown(HTMLParser):
    """Keeps headings and paragraph text from a public web page; drops navigation and scripts."""

    SKIP = {"script", "style", "nav", "header", "footer", "noscript", "svg", "form"}
    BLOCK = {"p", "li", "div", "section", "article", "br", "tr", "dd", "dt"}

    def __init__(self) -> None:
        super().__init__()
        self.out: list[str] = []
        self.skip = 0
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag == "title":
            self._in_title = True
        elif re.fullmatch(r"h[1-4]", tag):
            self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag in self.BLOCK:
            self.out.append("\n\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        elif tag == "title":
            self._in_title = False
        elif re.fullmatch(r"h[1-4]", tag):
            self.out.append("\n\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.out.append(" ".join(data.split()) + " " if data.strip() else "")

    def markdown(self) -> str:
        text = "".join(self.out)
        text = re.sub(r"[ \t]+\n", "\n", text)
        return re.sub(r"\n{3,}", "\n\n", text).strip()


def load_url(url: str, slug: str | None = None, title: str | None = None) -> Handbook:
    req = urllib.request.Request(url, headers={"User-Agent": "student-handbook-search/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - URLs come from sources.yaml
        html = resp.read().decode(resp.headers.get_content_charset() or "utf-8", "replace")
    parser = _HTMLToMarkdown()
    parser.feed(html)
    body = parser.markdown()
    title = title or parser.title.strip() or url
    return Handbook(slug=slug or slugify(title), title=title, source_url=url, body=body,
                    chunks=split_sections(body))


def store(conn: sqlite3.Connection, hb: Handbook) -> int:
    conn.execute("DELETE FROM documents WHERE slug = ?", (hb.slug,))
    cur = conn.execute(
        "INSERT INTO documents (slug, title, institution, audience, source_url, updated, body)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (hb.slug, hb.title, hb.institution, hb.audience, hb.source_url, hb.updated, hb.body),
    )
    doc_id = cur.lastrowid
    conn.executemany(
        "INSERT INTO chunks (doc_id, ordinal, section, heading, anchor, text) VALUES (?, ?, ?, ?, ?, ?)",
        [(doc_id, i, c.section, c.heading, c.anchor, c.text) for i, c in enumerate(hb.chunks)],
    )
    return doc_id


def build_index(db_path: str | Path, handbooks: list[Handbook]) -> dict:
    conn = db.connect(db_path)
    db.init(conn)
    with conn:
        for hb in handbooks:
            store(conn, hb)
        conn.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('optimize')")
    stats = {
        "documents": conn.execute("SELECT count(*) FROM documents").fetchone()[0],
        "chunks": conn.execute("SELECT count(*) FROM chunks").fetchone()[0],
    }
    conn.close()
    return stats
