import pytest

from handbook.draft import Draft, missing_quantity
from handbook.pipeline import ask
from handbook.verify import Sentence, verify
from handbook.search import search


@pytest.mark.parametrize(
    "question, heading",
    [
        ("How do I appeal a grade?", "Appealing a grade"),
        ("Can I keep a dog in my dorm room?", "Pets"),
        ("What happens if I'm sick on exam day?", "Missed exams and illness"),
        ("Can I use ChatGPT for my assignments?", "What counts as misconduct"),
    ],
)
def test_answers_cite_the_right_section(conn, question, heading):
    r = ask(conn, question)
    assert r["status"] == "answered"
    assert heading in [c["heading"] for c in r["citations"]]
    assert all(s["citations"] for s in r["sentences"]), "every sentence must cite a source"


@pytest.mark.parametrize(
    "question",
    [
        "What is the parking fee on campus?",
        "Who is the president of the university?",
        "Can I bring my car to campus?",
        "How much is rent for a single room?",
        "",
        "?!",
    ],
)
def test_declines_unsupported_questions(conn, question):
    r = ask(conn, question)
    assert r["status"] == "declined"
    assert r["reason"]["message"]


def test_decline_names_missing_terms(conn):
    r = ask(conn, "What is the parking fee on campus?")
    assert "parking" in r["evidence"]["missing"]


def test_vague_question_asks_for_clarification(conn):
    r = ask(conn, "When is the deadline?")
    assert r["status"] == "clarify"
    sections = {(o["handbook"], o["section"]) for o in r["options"]}
    assert len(sections) == len(r["options"]) >= 2


def test_clarified_question_is_answered(conn):
    r = ask(conn, "When is the deadline?")
    option = next(o for o in r["options"] if o["label"] == "Housing application deadline")
    r2 = ask(conn, option["question"], handbook=option["handbook"])
    assert r2["status"] == "answered"


def test_verifier_drops_uncited_and_invented_numbers(conn):
    passages = search(conn, "How do I appeal a grade?")[:2]
    verdict = verify(
        [
            Sentence("You can request a review from the examiner within four weeks.", [1]),
            Sentence("You can appeal within 30 days.", [1]),          # number not in source
            Sentence("Appeals are free of charge.", []),               # no citation
            Sentence("The examiner may raise the grade.", [9]),        # citation out of range
        ],
        passages,
    )
    assert [s.text for s in verdict.kept] == ["You can request a review from the examiner within four weeks."]
    assert len(verdict.dropped) == 3


class FakeDrafter:
    """Stands in for Claude: returns whatever it is told to."""

    mode = "llm"

    def __init__(self, draft):
        self._draft = draft

    def draft(self, question, passages, idf=None):
        return self._draft


def test_llm_hallucination_is_withheld(conn):
    fake = FakeDrafter(Draft("answered", [Sentence("Appeals cost 200 SEK and take 90 days.", [1])], mode="llm"))
    r = ask(conn, "How do I appeal a grade?", drafter=fake)
    assert r["status"] == "declined" and r["reason"]["code"] == "unverified"


def test_llm_insufficient_is_a_decline(conn):
    fake = FakeDrafter(Draft("insufficient", note="No fee is mentioned.", mode="llm"))
    r = ask(conn, "How do I appeal a grade?", drafter=fake)
    assert r["status"] == "declined" and r["reason"]["detail"] == "No fee is mentioned."


def test_llm_error_falls_back_to_extractive(conn):
    class Broken:
        mode = "llm"

        def draft(self, *a, **k):
            raise RuntimeError("network down")

    r = ask(conn, "How do I appeal a grade?", drafter=Broken())
    assert r["status"] == "answered" and r["mode"] == "extractive-fallback"


def test_citations_are_renumbered_in_order_of_use(conn):
    fake = FakeDrafter(Draft("answered", [
        Sentence("A student may request a review from the examiner within four weeks.", [2, 1]),
    ], mode="llm"))
    r = ask(conn, "How do I appeal a grade?", drafter=fake)
    if r["status"] == "answered":
        assert [c["n"] for c in r["citations"]] == list(range(1, len(r["citations"]) + 1))


@pytest.mark.parametrize(
    "question, sentences, missing",
    [
        ("How much is rent?", ["Rent is paid monthly in advance."], True),
        ("How much is the deposit?", ["The deposit is due on 1 June."], True),   # a date is not a price
        ("How much is the fee?", ["The fee is 500 SEK."], False),
        ("How many times can I retake?", ["At most five times."], False),
        ("Can I keep a pet?", ["Pets are not allowed."], False),
    ],
)
def test_quantity_questions_need_an_amount(question, sentences, missing):
    assert missing_quantity(question, sentences) is missing
