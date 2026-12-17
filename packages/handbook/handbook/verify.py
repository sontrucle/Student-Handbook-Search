"""Post-answer check: every sentence must cite a passage that actually supports it."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .search import Passage
from .text import DOMAIN_STOPWORDS, content_terms, stems_of, term_in

MIN_SENTENCE_SUPPORT = 0.5
NUMBER_RE = re.compile(r"\d+(?:[.,:]\d+)?")


@dataclass
class Sentence:
    text: str
    citations: list[int]


@dataclass
class Verdict:
    kept: list[Sentence]
    dropped: list[dict]


def _support(sentence: str, sources: list[Passage]) -> tuple[float, list[str]]:
    blob = " ".join(p.section + " " + p.heading + " " + p.text for p in sources)
    stems = stems_of(blob)
    terms = [t for t in content_terms(sentence) if t not in DOMAIN_STOPWORDS and not t.isdigit()]
    if not terms:
        return 1.0, []
    missing = [t for t in terms if not term_in(t, stems)]
    return 1 - len(missing) / len(terms), missing


def verify(sentences: list[Sentence], passages: list[Passage]) -> Verdict:
    kept, dropped = [], []
    for s in sentences:
        valid = sorted({c for c in s.citations if 1 <= c <= len(passages)})
        if not valid:
            dropped.append({"text": s.text, "why": "no valid citation"})
            continue
        sources = [passages[c - 1] for c in valid]
        source_text = " ".join(p.text for p in sources)
        bad_numbers = [n for n in NUMBER_RE.findall(s.text) if n not in source_text]
        if bad_numbers:
            dropped.append({"text": s.text, "why": f"number not in source: {', '.join(bad_numbers)}"})
            continue
        support, missing = _support(s.text, sources)
        if support < MIN_SENTENCE_SUPPORT:
            dropped.append({"text": s.text, "why": f"weak support (missing: {', '.join(missing[:5])})"})
            continue
        kept.append(Sentence(s.text.strip(), valid))
    return Verdict(kept, dropped)
