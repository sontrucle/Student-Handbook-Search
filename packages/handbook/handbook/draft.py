"""Answer drafting: Claude when an API key is configured, an extractive drafter otherwise.

Both drafters return the same shape: a status plus a list of sentences, each with the
numbers of the passages it relies on. The verifier checks that shape afterwards.
"""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass, field

from .search import IdfTable, Passage
from .text import SYNONYMS, evidence_terms, sentences, stems_of, term_in
from .verify import Sentence

log = logging.getLogger(__name__)


@dataclass
class Draft:
    status: str  # "answered" | "insufficient" | "refused"
    sentences: list[Sentence] = field(default_factory=list)
    note: str | None = None
    mode: str = "extractive"


# --------------------------------------------------------------------------- extractive

COUNT_Q = re.compile(r"\bhow (many|long|often)\b", re.I)
MONEY_Q = re.compile(r"\b(how much|cost|costs|price|fee|fees|amount|charge)\b", re.I)
COUNT_A = re.compile(
    r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|thirty|half|once|"
    r"twice|no limit|unlimited)\b",
    re.I,
)
MONEY_A = re.compile(r"\d|[$€£]|\b(free|no charge|no fee|sek|eur|usd)\b", re.I)


def missing_quantity(question: str, picked: list[str]) -> bool:
    """A 'how much'/'how many' question needs an answer that states an amount."""
    if MONEY_Q.search(question):
        return not any(MONEY_A.search(s) for s in picked)
    if COUNT_Q.search(question):
        return not any(COUNT_A.search(s) for s in picked)
    return False


class ExtractiveDrafter:
    """Picks the handbook sentences that best match the question. Never writes new text."""

    mode = "extractive"
    MAX_SENTENCES = 3

    def _score(self, sentence: str, heading: str, terms: list[str], idf: IdfTable) -> float:
        stems = stems_of(sentence)
        head = stems_of(heading)
        score = 0.0
        for t in terms:
            variants = [t, *[p for s in SYNONYMS.get(t, ()) for p in s.split("-")]]
            w = idf.idf(t) if idf.df(t) else 1.0
            if any(term_in(v, stems) for v in variants):
                score += w
            elif any(term_in(v, head) for v in variants):
                score += 0.35 * w
        return score

    def draft(self, question: str, passages: list[Passage], idf: IdfTable) -> Draft:
        terms = evidence_terms(question)
        scored: list[tuple[float, int, int, str]] = []
        for pi, p in enumerate(passages[:3]):
            rank_penalty = 1.0 - 0.15 * pi
            for si, s in enumerate(sentences(p.text)):
                scored.append((self._score(s, p.heading, terms, idf) * rank_penalty, pi, si, s))
        if not scored:
            return Draft("insufficient", note="No sentences to quote.")
        best = max(x[0] for x in scored)
        if best <= 0:
            return Draft("insufficient", note="No sentence matches the question.")
        # Sentences from the best passage need 60% of the top score; other passages 90%,
        # so a loosely related passage cannot pad the answer.
        picked = sorted(
            [x for x in scored if x[0] >= (0.6 if x[1] == 0 else 0.9) * best],
            key=lambda x: -x[0],
        )[: self.MAX_SENTENCES]
        picked.sort(key=lambda x: (x[1], x[2]))
        if missing_quantity(question, [x[3] for x in picked]):
            return Draft("insufficient", note="The handbooks cover this topic but do not state an amount.")
        return Draft(
            "answered",
            [Sentence(text=s, citations=[pi + 1]) for _, pi, _, s in picked],
            mode=self.mode,
        )


# --------------------------------------------------------------------------- Claude

SYSTEM_PROMPT = """You answer students' questions using only the handbook passages you are given.

How to answer:
- Use only facts stated in the passages. Do not use general knowledge, typical university \
practice, or guesses, even if they seem likely to be true.
- Write 1 to 4 short, plain sentences addressed to the student ("you"). Lead with the direct \
answer, then the conditions or deadlines that matter.
- Every sentence must cite the passage numbers that support it. Keep numbers, dates and \
deadlines exactly as written in the passage.
- If the passages do not contain the answer, or only answer part of it, set status to \
"insufficient", return no sentences, and say in `missing` what information is absent. \
A partial answer that leaves out what the student asked is worse than no answer.
- If the question asks about a different institution or topic than the passages cover, \
treat it as insufficient."""

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["answered", "insufficient"]},
        "sentences": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "citations": {"type": "array", "items": {"type": "integer"}},
                },
                "required": ["text", "citations"],
                "additionalProperties": False,
            },
        },
        "missing": {"type": "string"},
    },
    "required": ["status", "sentences", "missing"],
    "additionalProperties": False,
}


def format_passages(passages: list[Passage]) -> str:
    blocks = []
    for i, p in enumerate(passages, 1):
        blocks.append(
            f'<passage number="{i}" handbook="{p.doc_title}" section="{p.label}">\n{p.text}\n</passage>'
        )
    return "\n\n".join(blocks)


class ClaudeDrafter:
    mode = "llm"

    def __init__(self, model: str | None = None, effort: str | None = None) -> None:
        import anthropic  # imported lazily so the extractive mode needs no SDK

        self.anthropic = anthropic
        self.client = anthropic.Anthropic(max_retries=2, timeout=60.0)
        self.model = model or os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5")
        self.effort = effort or os.getenv("ANTHROPIC_EFFORT", "medium")
        self.use_fallbacks = os.getenv("ANTHROPIC_FALLBACKS", "true").lower() != "false"

    def _create(self, question: str, passages: list[Passage]):
        kwargs = dict(
            model=self.model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": f"{format_passages(passages)}\n\nStudent question: {question}",
                }
            ],
            output_config={
                "effort": self.effort,
                "format": {"type": "json_schema", "schema": ANSWER_SCHEMA},
            },
        )
        if self.use_fallbacks:
            # If a safety classifier declines, the API re-runs the request on a fallback model.
            return self.client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs
            )
        return self.client.messages.create(**kwargs)

    def draft(self, question: str, passages: list[Passage], idf: IdfTable | None = None) -> Draft:
        response = self._create(question, passages)
        if response.stop_reason == "refusal":
            return Draft("refused", note="The model declined this question.", mode=self.mode)
        if response.stop_reason == "max_tokens":
            return Draft("insufficient", note="The draft was cut off.", mode=self.mode)
        text = next((b.text for b in response.content if b.type == "text"), "")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            log.warning("unparseable model output: %r", text[:200])
            return Draft("insufficient", note="The draft could not be read.", mode=self.mode)
        if data.get("status") != "answered":
            return Draft("insufficient", note=data.get("missing") or None, mode=self.mode)
        return Draft(
            "answered",
            [Sentence(s["text"], [int(c) for c in s.get("citations", [])]) for s in data["sentences"]],
            mode=self.mode,
        )


def make_drafter():
    """Claude if credentials are configured, otherwise the extractive drafter."""
    if os.getenv("LLM_MODE", "auto") == "off":
        return ExtractiveDrafter()
    if os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"):
        try:
            return ClaudeDrafter()
        except Exception as exc:  # SDK missing or misconfigured
            log.warning("Claude drafter unavailable (%s); using extractive mode", exc)
    return ExtractiveDrafter()
