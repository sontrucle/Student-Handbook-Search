"""Ingestion job: reads local Markdown handbooks and public URLs, writes the SQLite index."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import yaml

from handbook.ingest import Handbook, build_index, load_markdown, load_url


def collect(handbook_dir: Path, sources_file: Path | None) -> list[Handbook]:
    books: list[Handbook] = []
    for path in sorted(handbook_dir.glob("*.md")):
        hb = load_markdown(path)
        print(f"  • {hb.title:<45} {len(hb.chunks):>3} sections   ({path.name})")
        books.append(hb)
    if sources_file and sources_file.exists():
        cfg = yaml.safe_load(sources_file.read_text()) or {}
        for src in cfg.get("urls") or []:
            try:
                hb = load_url(src["url"], slug=src.get("slug"), title=src.get("title"))
            except Exception as exc:  # keep going: one dead link must not block the index
                print(f"  ! skipped {src.get('url')}: {exc}", file=sys.stderr)
                continue
            print(f"  • {hb.title:<45} {len(hb.chunks):>3} sections   ({src['url']})")
            books.append(hb)
    return books


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--handbooks", default=os.getenv("HANDBOOK_DIR", "data/handbooks"))
    ap.add_argument("--sources", default=os.getenv("SOURCES_FILE", "data/sources.yaml"))
    ap.add_argument("--db", default=os.getenv("DATABASE_PATH", "data/handbooks.db"))
    ap.add_argument("--fresh", action="store_true", help="delete the database before indexing")
    args = ap.parse_args()

    db_path = Path(args.db)
    if args.fresh and db_path.exists():
        for suffix in ("", "-wal", "-shm"):
            Path(str(db_path) + suffix).unlink(missing_ok=True)

    started = time.perf_counter()
    print(f"Indexing handbooks into {db_path}")
    books = collect(Path(args.handbooks), Path(args.sources) if args.sources else None)
    if not books:
        print("No handbooks found.", file=sys.stderr)
        return 1
    stats = build_index(db_path, books)
    took = (time.perf_counter() - started) * 1000
    print(f"Done: {stats['documents']} handbooks, {stats['chunks']} sections in {took:.0f} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
