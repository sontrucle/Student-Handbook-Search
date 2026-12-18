"""The ask pipeline: retrieve → check evidence → check ambiguity → draft → verify.

The answer is either grounded in cited passages, a clarifying question, or a decline
that says why. There is no path that returns uncited text.
"""

from __future__ import annotations

import logging
import re
import sqlite3
import time

from . import guard
from .draft import Draft, ExtractiveDrafter, missing_quantity
from .search import IdfTable, Passage, search
from .text import content_terms
from .verify import verify

log = logging.getLogger(__name__)

MAX_QUESTION_CHARS = 500
CONTEXT_PASSAGES = 5

REASONS = {
    "empty": "Ask a full question, for example “How do I appeal a grade?”.",
    "too_long": f"Keep questions under {MAX_QUESTION_CHARS} characters.",
    "no_match": "None of the handbooks mention this topic.",
    "not_covered": "The handbooks touch on related topics, but nothing that answers this question.",
    "model_insufficient": "The closest passages don't contain enough to answer this safely.",
    "unverified": "A draft was written, but none of it could be matched to a source, so it was withheld.",
    "refused": "This question can't be answered here.",
}


def _decline(code: str, *, detail: str | None = None, evidence=None, related=None) -> dict:
    return {
        "status": "declined",
        "reason": {"code": code, "message": REASONS[code], "detail": detail},
        "evidence": evidence.to_dict() if evidence else None,
        "related": [p.to_dict() for p in (related or [])[:3]],
    }


def _render(kept, passages: list[Passage]) -> tuple[str, list[dict], list[dict]]:
    """Renumber citations 1..n in order of first use and build the citation list."""
    order: dict[int, int] = {}
    out_sentences = []
    for s in kept:
        nums = []
        for c in s.citations:
            order.setdefault(c, len(order) + 1)
            nums.append(order[c])
        out_sentences.append({"text": s.text, "citations": nums})
    citations = []
    for old, new in sorted(order.items(), key=lambda kv: kv[1]):
        d = passages[old - 1].to_dict()
        d["n"] = new
        citations.append(d)
    answer = " ".join(
        re.sub(r"\s*\[\d+(?:,\s*\d+)*\]\s*$", "", s["text"]) + " " + "".join(f"[{n}]" for n in s["citations"])
        for s in out_sentences
    )
    return answer.strip(), out_sentences, citations


def ask(
    conn: sqlite3.Connection,
    question: str,
    *,
    handbook: str | None = None,
    drafter=None,
) -> dict:
    started = time.perf_counter()
    result = _ask(conn, (question or "").strip(), handbook, drafter or ExtractiveDrafter())
    result["question"] = question
    result["handbook"] = handbook
    result["latency_ms"] = int((time.perf_counter() - started) * 1000)
    return result


def _ask(conn, question: str, handbook: str | None, drafter) -> dict:
    mode = getattr(drafter, "mode", "extractive")
    if len(content_terms(question)) == 0:
        return {**_decline("empty"), "mode": mode}
    if len(question) > MAX_QUESTION_CHARS:
        return {**_decline("too_long"), "mode": mode}

    idf = IdfTable(conn)
    passages = search(conn, question, handbook=handbook, limit=8)
    if not passages:
        return {**_decline("no_match"), "mode": mode}

    # 1. Is there evidence for every important word in the question?
    evidence = guard.assess(question, passages, idf)
    if evidence.coverage < guard.MIN_COVERAGE:
        missing = ", ".join(f"“{t}”" for t in evidence.missing[:4])
        return {
            **_decline("not_covered", detail=f"Not found in the handbooks: {missing}.",
                       evidence=evidence, related=passages),
            "mode": mode,
        }

    # 2. Is the question specific enough to have one answer?
    ambiguity = guard.detect_ambiguity(question, passages)
    if ambiguity:
        return {
            "status": "clarify",
            "message": "This could mean a few different things. Which one do you mean?",
            "options": ambiguity.to_dicts(question),
            "evidence": evidence.to_dict(),
            "mode": mode,
        }

    # 3. Draft from the top passages only.
    context = passages[:CONTEXT_PASSAGES]
    try:
        draft: Draft = drafter.draft(question, context, idf)
    except Exception as exc:
        log.warning("drafter %s failed (%s); falling back to extractive", mode, exc)
        mode = "extractive-fallback"
        draft = ExtractiveDrafter().draft(question, context, idf)

    if draft.status == "refused":
        return {**_decline("refused", evidence=evidence), "mode": mode}
    if draft.status != "answered" or not draft.sentences:
        return {
            **_decline("model_insufficient", detail=draft.note, evidence=evidence, related=context),
            "mode": mode,
        }

    # 4. Every sentence must cite a passage that supports it.
    verdict = verify(draft.sentences, context)
    if not verdict.kept:
        return {
            **_decline("unverified", evidence=evidence, related=context),
            "dropped": verdict.dropped,
            "mode": mode,
        }

    # 5. "How much / how many" needs an amount, whichever drafter wrote the answer.
    if missing_quantity(question, [s.text for s in verdict.kept]):
        return {
            **_decline("model_insufficient",
                       detail="The handbooks cover this topic but don't state the amount you asked about.",
                       evidence=evidence, related=context),
            "mode": mode,
        }

    answer, sentences, citations = _render(verdict.kept, context)
    return {
        "status": "answered",
        "answer": answer,
        "sentences": sentences,
        "citations": citations,
        "dropped": verdict.dropped,
        "evidence": evidence.to_dict(),
        "related": [p.to_dict() for p in passages if p.id not in {c["id"] for c in citations}][:3],
        "mode": mode,
    }
