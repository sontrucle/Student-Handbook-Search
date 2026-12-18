"""Small, dependency-free text helpers shared by ingestion, search and grounding."""

from __future__ import annotations

import re
import unicodedata

WORD_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")

# Words that carry no information for matching a question to a handbook passage.
STOPWORDS = frozenset(
    """
    a about above after again against all am an and any are as at be because been before being
    below between both but by can could did do does doing done down during each else ever few for
    from further get gets getting got had has have having he her here hers him his how i if in into
    is it its itself just let lets me might more most must my myself no nor not now of off on once
    only or other our ours out over own per please same shall she should so some such than that the
    their theirs them then there these they this those through to too under until up upon us very
    was we were what when where which while who whom why will with within without would you your
    yours yourself tell know need want wants like also anything something someone anyone thing
    things way ways happen happens really much many
    """.split()
)

# Words that appear almost everywhere in a university handbook. They are kept for
# retrieval but never count as evidence that a passage answers the question.
DOMAIN_STOPWORDS = frozenset(
    """
    northbridge university student students handbook guide rule rules policy policies allowed
    allow may can do does i my
    """.split()
)

# Everyday words students use that the handbooks phrase differently.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "dorm": ("housing", "residence"),
    "dorms": ("housing", "residence"),
    "accommodation": ("housing",),
    "roommate": ("resident",),
    "cheating": ("misconduct", "integrity"),
    "cheat": ("misconduct", "integrity"),
    "plagiarise": ("plagiarism",),
    "plagiarize": ("plagiarism",),
    "chatgpt": ("generative", "ai"),
    "ai": ("generative",),
    "retake": ("re-sit", "resit"),
    "retakes": ("re-sit", "resit"),
    "resit": ("re-sit",),
    "fail": ("failed", "fails"),
    "failed": ("fail",),
    "sick": ("ill", "illness", "medical"),
    "ill": ("illness", "medical"),
    "late": ("delay", "deadline", "later"),
    "visa": ("residence", "permit"),
    "job": ("work", "working"),
    "work": ("working",),
    "pet": ("pets",),
    "dog": ("pets",),
    "cat": ("pets",),
    "drop": ("dropping", "withdrawn"),
    "quit": ("dropping", "withdrawn"),
    "appeal": ("appealing", "review"),
    "complain": ("appeal", "review"),
    "grade": ("grades", "grading"),
    "marks": ("grade", "results"),
    "fees": ("fee", "tuition"),
    "pay": ("paid", "payment"),
    "break": ("leave", "absence"),
    "pause": ("leave", "absence"),
    "noise": ("quiet",),
    "loud": ("quiet",),
    "friend": ("guest", "guests"),
    "friends": ("guest", "guests"),
    "girlfriend": ("guest",),
    "boyfriend": ("guest",),
    "repair": ("repairs", "maintenance"),
    "broken": ("repair",),
    "disability": ("accommodations",),
    "essay": ("assignment", "coursework"),
    "essays": ("assignment", "coursework"),
    "homework": ("assignment", "coursework"),
    "thesis": ("degree", "project"),
    "penalty": ("sanction", "loses", "fine"),
    "penalties": ("sanction", "loses", "fine"),
    "punishment": ("sanction",),
    "consequences": ("sanction",),
    "plagiarism": ("misconduct",),
    "documents": ("proof", "passport", "certificate"),
    "paperwork": ("proof", "passport", "certificate"),
    "cost": ("fee", "rent"),
    "price": ("fee", "rent"),
    "extra": ("accommodations",),
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower().replace("’", "'")


def words(text: str) -> list[str]:
    return WORD_RE.findall(normalize(text))


def content_terms(text: str) -> list[str]:
    """Distinct informative terms in question order."""
    seen: dict[str, None] = {}
    for w in words(text):
        w = w.split("'")[0]
        if len(w) < 2 or w in STOPWORDS:
            continue
        seen.setdefault(w, None)
    return list(seen)


def evidence_terms(text: str) -> list[str]:
    return [t for t in content_terms(text) if t not in DOMAIN_STOPWORDS]


def expand(terms: list[str]) -> list[str]:
    out: dict[str, None] = {}
    for t in terms:
        out.setdefault(t, None)
        for s in SYNONYMS.get(t, ()):
            for part in s.split("-"):
                out.setdefault(part, None)
    return list(out)


def stem(word: str) -> str:
    """A deliberately crude stemmer: good enough to match 'registering' with 'registration'."""
    for suffix in ("ations", "ation", "ings", "ing", "ies", "ied", "ions", "ion", "ers", "er",
                   "ed", "es", "ly"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)]
    # Plain plurals, also for short words ("fees" -> "fee"), but not "ss" ("class").
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def term_in(term: str, haystack_stems: set[str]) -> bool:
    st = stem(term)
    if st in haystack_stems:
        return True
    if len(st) >= 5:
        return any(h.startswith(st[:5]) for h in haystack_stems if len(h) >= 5)
    return False


def stems_of(text: str) -> set[str]:
    return {stem(w) for w in words(text)}


_SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"(])")


def sentences(text: str) -> list[str]:
    parts = []
    for block in re.split(r"\n\s*\n", text.strip()):
        block = " ".join(block.split())
        parts.extend(s.strip() for s in _SENT_RE.split(block) if s.strip())
    return parts


def slugify(text: str) -> str:
    return "-".join(words(text))[:80] or "section"
