"""Pre-answer checks: is there enough evidence, and is the question specific enough?

Both checks run before any LLM call, so an unsupported or ambiguous question never
gets a chance to be answered from the model's general knowledge.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .search import IdfTable, Passage
from .text import SYNONYMS, evidence_terms, stems_of, term_in

MIN_COVERAGE = 0.6          # share of the question's (IDF-weighted) terms the passages must contain
VAGUE_MAX_TERMS = 2         # questions with this few informative terms may be ambiguous
AMBIGUITY_SCORE_RATIO = 0.5 # competing passages must score within this ratio of the best one
TOP_K_EVIDENCE = 3


@dataclass
class Evidence:
    coverage: float
    terms: list[str]
    covered: list[str]
    missing: list[str]
    passages: list[Passage] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "coverage": round(self.coverage, 3),
            "terms": self.terms,
            "covered": self.covered,
            "missing": self.missing,
            "passages_considered": len(self.passages),
        }


def _variants(term: str) -> list[str]:
    out = [term]
    for syn in SYNONYMS.get(term, ()):
        out.extend(p for p in syn.split("-") if p)
    return out


def _covers(term: str, stems: set[str]) -> bool:
    return any(term_in(v, stems) for v in _variants(term))


def term_weight(term: str, idf: IdfTable) -> float:
    if idf.df(term):
        return idf.idf(term)
    known = [idf.idf(v) for v in _variants(term)[1:] if idf.df(v)]
    return min(known) if known else idf.idf(term)


def assess(question: str, passages: list[Passage], idf: IdfTable) -> Evidence:
    terms = evidence_terms(question)
    top = passages[:TOP_K_EVIDENCE]
    stems = set().union(*(stems_of(p.section + " " + p.heading + " " + p.text) for p in top)) if top else set()
    covered, missing, got, total = [], [], 0.0, 0.0
    for t in terms:
        w = term_weight(t, idf)
        total += w
        if _covers(t, stems):
            covered.append(t)
            got += w
        else:
            missing.append(t)
    coverage = got / total if total else 0.0
    return Evidence(coverage, terms, covered, missing, top)


@dataclass
class Ambiguity:
    options: list[Passage]

    def to_dicts(self, question: str) -> list[dict]:
        return [
            {
                "label": p.heading,
                "handbook": p.doc_slug,
                "handbook_title": p.doc_title,
                "section": p.section,
                "question": f"{p.heading}: {question}",
                "snippet": p.snippet,
            }
            for p in self.options
        ]


def detect_ambiguity(question: str, passages: list[Passage]) -> Ambiguity | None:
    terms = evidence_terms(question)
    if not passages or len(terms) > VAGUE_MAX_TERMS:
        return None
    best = passages[0].score
    seen: set[tuple[str, str]] = set()
    options: list[Passage] = []
    for p in passages[:6]:
        if p.score < best * AMBIGUITY_SCORE_RATIO:
            break
        stems = stems_of(p.section + " " + p.heading + " " + p.text)
        if not all(_covers(t, stems) for t in terms):
            continue
        key = (p.doc_slug, p.section)  # one option per topic
        if key in seen:
            continue
        seen.add(key)
        options.append(p)
    # A multi-word question whose words all appear in exactly one heading is specific enough.
    if len(terms) >= 2:
        titled = [p for p in options if all(_covers(t, stems_of(p.section + " " + p.heading)) for t in terms)]
        if len(titled) == 1:
            return None
    # Ambiguous only when the competing passages are about different topics.
    if len({(p.doc_slug, p.section) for p in options}) >= 2:
        return Ambiguity(options[:4])
    return None
