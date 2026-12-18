from handbook.ingest import parse_front_matter, split_sections
from handbook.search import IdfTable, fts_query, search


def test_front_matter_and_sections():
    meta, body = parse_front_matter("---\ntitle: T\nslug: t\n---\n# T\n\nIntro.\n\n## A\n\n### B\n\nText b.\n")
    assert meta == {"title": "T", "slug": "t"}
    chunks = split_sections(body)
    assert [(c.section, c.heading) for c in chunks] == [("Overview", "Overview"), ("A", "B")]
    assert chunks[1].anchor == "b"


def test_fts_query_strips_syntax():
    assert fts_query(['ab"cd', "re", ""]) == '"abcd"* OR "re"'


def test_search_ranks_heading_match_first(conn):
    hits = search(conn, "How do I appeal a grade?")
    assert hits[0].heading == "Appealing a grade"
    assert hits[0].url == "/read/academic-regulations#appealing-a-grade"


def test_search_respects_handbook_filter(conn):
    hits = search(conn, "deadline", handbook="student-housing")
    assert hits and all(h.doc_slug == "student-housing" for h in hits)


def test_search_ignores_fts_operators(conn):
    assert search(conn, 'NEAR( "exam" OR * -') is not None


def test_hyphenated_words_do_not_match_on_fragments(conn):
    headings = [h.heading for h in search(conn, "re-sit", limit=5)]
    assert headings[0] == "Re-sit examinations"
    assert "Reporting a repair" not in headings


def test_short_terms_are_not_prefix_matched(conn):
    # "car" must not count documents that only mention "care".
    assert IdfTable(conn).df("car") == 0
