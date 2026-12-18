<div align="center">

<img src="docs/logo.svg" width="72" alt="Student Handbook Search logo: an open book with a magnifying glass" />

<h1>Student Handbook Search</h1>

<h3>Answers from the handbook, with the section they came from. Or an honest “I can’t find that”.</h3>

<p>
  <a href="#evaluation"><img alt="Evaluation: 38/38 tuned, 15/18 held out" src="https://img.shields.io/badge/eval-38%2F38%20tuned%20%C2%B7%2015%2F18%20held%20out-f2b705?style=for-the-badge&labelColor=15191c" /></a>
</p>

<p>
  Ask a question in plain words.<br/>
  Get a short answer where every sentence links to the handbook section it came from.<br/>
  If the handbooks don’t cover it, you’re told what’s missing instead of getting a guess.<br/>
  If the question could mean several things, you’re asked which one.<br/>
</p>

<p>
  <b><a href="#try-it">Run it in one command</a></b> &nbsp;·&nbsp; <a href="#how-it-decides">How it decides</a> &nbsp;·&nbsp; <a href="#evaluation">Evaluation</a>
</p>

<p>
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776ab?logo=python&logoColor=white&labelColor=15191c" />
  <img alt="FastAPI" src="https://img.shields.io/badge/api-FastAPI-009688?logo=fastapi&logoColor=white&labelColor=15191c" />
  <img alt="SQLite FTS5" src="https://img.shields.io/badge/search-SQLite%20FTS5-0f80cc?logo=sqlite&logoColor=white&labelColor=15191c" />
  <img alt="Claude" src="https://img.shields.io/badge/LLM-Claude-d97757?logo=anthropic&logoColor=white&labelColor=15191c" />
  <img alt="Docker Compose" src="https://img.shields.io/badge/runs%20on-Docker%20Compose-2496ed?logo=docker&logoColor=white&labelColor=15191c" />
</p>

<img width="100%" src="docs/shots/demo.gif" alt="Animated walkthrough: the home screen, an answer whose sentences cite a handbook section, the cited passage opened in a side drawer, a declined question about parking fees, and a clarifying question for 'When is the deadline?'" />
<sub>Home → a cited answer → the source passage → a question the handbooks can’t answer → a question that needs one more detail.</sub>

<br/><br/>

<a href="#the-problem">The problem</a> · <a href="#what-it-does">What it does</a> · <a href="#how-it-decides">How it decides</a> · <a href="#evaluation">Evaluation</a> · <a href="#built-as-services">Services</a> · <a href="#try-it">Try it</a> · <a href="#api">API</a> · <a href="#project-layout">Layout</a>

</div>

## The problem

Student handbooks hold the rules that decide whether you can re-sit an exam, keep a pet, or work while on a study permit. They are long, split across several documents, and written in institutional language. Students search them with a few words, miss the right section, and ask a chatbot instead.

A general chatbot is the wrong tool for this. Asked about a deadline it doesn’t know, it will usually produce a plausible one. For rules with consequences, **a confident wrong answer is worse than no answer**.

This project is a handbook search that is allowed to say no. It answers only when a handbook passage supports the answer, shows that passage, and otherwise says exactly what it couldn’t find.

| **3** | **42** | **0** | **~3 ms** |
|:---:|:---:|:---:|:---:|
| sample handbooks indexed | sections searchable | unsupported answers on the tuned eval set | median answer time, extractive mode |

## What it does

### Every sentence cites its section

<table>
<tr>
<td width="60%"><img src="docs/shots/answer.png" alt="An answer to 'How many times can I retake an exam?' with three sentences, each followed by a numbered citation chip. Hovering a chip highlights the sentences and the source card it refers to." /></td>
<td width="40%" valign="top">
<b>Citations you can check.</b><br/>
Each sentence ends with a numbered chip. Hover it and the sentence, the chip and its source card light up together. Click it to read the full passage.<br/><br/>
<b>Evidence meter.</b><br/>
Shows how much of your question the sources actually cover, weighted so rare words like “parking” count more than common ones like “exam”.<br/><br/>
<b>Shareable.</b><br/>
Every answer has its own URL (<code>/?q=…&amp;hb=…</code>), and <b>Copy</b> puts the answer and its source links on the clipboard.
</td>
</tr>
</table>

### When the handbooks don’t say, it says so

<table>
<tr>
<td width="50%"><img src="docs/shots/decline.png" alt="A declined question: 'What is the parking fee on campus?'. The card says it can't find this in the handbooks, crosses out the missing word 'parking', and lists the closest sections below." /></td>
<td width="50%"><img src="docs/shots/clarify.png" alt="A clarifying question for 'When is the deadline?': two options, 'Housing application deadline' from the Student Housing Handbook and 'Extensions' from the Academic Regulations Handbook." /></td>
</tr>
<tr>
<td align="center"><b>Declines name what’s missing</b><br/><sub>The word the handbooks never mention is crossed out, and the closest sections are offered in case they help.</sub></td>
<td align="center"><b>Vague questions get a follow-up</b><br/><sub>“When is the deadline?” matches unrelated sections, so you pick the one you mean instead of getting a coin flip.</sub></td>
</tr>
</table>

### Read the source without losing your place

<table>
<tr>
<td width="33%"><img src="docs/shots/drawer.png" alt="A side drawer showing the full 'Missed exams and illness' passage with the quoted sentence highlighted." /></td>
<td width="33%"><img src="docs/shots/reader.png" alt="The in-app handbook reader with a table of contents on the left and the cited section highlighted." /></td>
<td width="33%"><img src="docs/shots/search.png" alt="Search-sections mode listing the sections that match 're-sit' with highlighted terms." /></td>
</tr>
<tr>
<td align="center"><b>Passage drawer</b><br/><sub>The quoted sentences are highlighted in context.</sub></td>
<td align="center"><b>Handbook reader</b><br/><sub>Deep links land on the cited section, with a live table of contents.</sub></td>
<td align="center"><b>Search sections</b><br/><sub>Plain ranked search when you want to browse.</sub></td>
</tr>
</table>

<table>
<tr>
<td width="70%"><img src="docs/shots/dark.png" alt="The answer view in dark mode." /></td>
<td width="30%"><img src="docs/shots/mobile.png" alt="The answer view on a phone-sized screen in dark mode." /></td>
</tr>
<tr>
<td align="center" colspan="2"><sub>Dark mode follows the system and can be toggled. The layout works down to phone width. Keyboard: <code>/</code> or <code>Ctrl/⌘ K</code> to search, <code>Esc</code> to clear, <code>↑</code> to recall the last question. Motion is reduced when the OS asks for it.</sub></td>
</tr>
</table>

## How it decides

Every question runs the same five checks. Two happen **before** any text is drafted, so the language model never sees a question the handbooks can’t support. One happens **after**, so it never gets the last word either.

```mermaid
flowchart LR
    Q["Question"] --> R["Retrieve<br/>BM25 over SQLite FTS5"]
    R --> E{"Evidence<br/>≥ 60% of key terms<br/>in top passages?"}
    E -- no --> D1["Decline<br/>names the missing words"]
    E -- yes --> A{"Ambiguous?<br/>short question,<br/>several unrelated sections"}
    A -- yes --> C["Ask which one"]
    A -- no --> DR["Draft<br/>Claude, or quote sentences"]
    DR --> V{"Verify each sentence<br/>valid citation, numbers in source,<br/>words in source"}
    V -- nothing survives --> D2["Decline<br/>unverified"]
    V -- ok --> AN["Answer with citations"]
```

| Step | What it checks | Why |
|---|---|---|
| **Retrieve** | Heading-weighted BM25 over section chunks, with a small synonym map (“dorm” → housing, “retake” → re-sit, “ChatGPT” → generative AI). | Students don’t use handbook vocabulary. |
| **Evidence** | Share of the question’s informative words found in the top 3 passages, weighted by IDF. Words that never appear in any handbook get the highest weight. | “What is the **parking** fee?” shares “fee” with the tuition section. The missing word is the one that matters. |
| **Ambiguity** | Questions with one or two informative words that match sections in different topics within half the top score. | “When is the deadline?” has at least two right answers. |
| **Draft** | With an API key: Claude writes 1–4 sentences as structured JSON, each with passage numbers, and may return `insufficient`. Without a key: the best-matching handbook sentences are quoted. | Both drafters produce the same shape, so the same verifier checks both. |
| **Verify** | Drops any sentence with no valid citation, with a number not in the cited passage, or with fewer than half its words in the source. “How much / how many” answers must contain an amount. | Catches invented deadlines and prices, the most damaging kind of wrong answer. |

Dropped sentences aren’t hidden. The answer card lists them under “removed because they couldn’t be matched to a source”.

## Evaluation

[`eval/questions.yaml`](eval/questions.yaml) states what the app **should** do for each question: answer and cite a specific section, decline, or ask for clarification. [`eval/holdout.yaml`](eval/holdout.yaml) was written after tuning finished and was never used to change the code.

| Set | Right behaviour | Answered from the right section | Declined unsupported | Clarified ambiguous | Unsupported answers |
|---|:---:|:---:|:---:|:---:|:---:|
| Tuned (38) | **38/38** | 25/25 | 10/10 | 3/3 | **0** |
| Held out (18) | **15/18** | 8/10 | 5/6 | 2/2 | **1** |

<sub>Extractive mode (no API key), so anyone can reproduce these numbers with <code>make eval</code> and <code>make holdout</code>. Results are saved to <a href="eval/results/">eval/results/</a>.</sub>

**What the first run found.** The first evaluation scored 32/38 and answered two questions it shouldn’t have. The fixes went after causes, not individual questions:

- “Can I bring my **car** to campus?” was answered because “car” was prefix-matched to “care” when weighting words. Short words are now matched exactly.
- “How much does tuition cost?” was answered with a payment **date**, because any digit counted as an amount. Money questions now need a currency amount, in both drafting modes.
- “penalty”, “documents” and “consequences” weren’t linked to the handbook’s words (“loses a grade step”, “proof of admission”, “sanctions”).

**What the held-out set still gets wrong.** Two misses are over-cautious (“Can I leave the exam hall early?” and “When do I get my deposit back?” were declined because “early” and “back” aren’t in the text). One is a real miss: “Who is my study adviser?” quotes a sentence that mentions study advisers but doesn’t say who yours is. Extractive mode matches words and can’t tell what kind of answer a question wants; that is the gap the Claude drafter is there to close, and its `insufficient` status is checked by the same verifier.

## Built as services

```mermaid
flowchart LR
    U(["Browser"]) --> W["web<br/>nginx: UI + /api proxy"]
    W -- "/api/*" --> A["api<br/>FastAPI"]
    I["ingest<br/>one-shot job"] -- "builds" --> DB[("index volume<br/>SQLite + FTS5")]
    A --> DB
    A -. "optional" .-> CL["Claude API"]
    EV["eval<br/>profile: eval"] -- "/api/ask" --> A
    H["data/handbooks/*.md<br/>data/sources.yaml"] --> I
```

| Service | What it does |
|---|---|
| **ingest** | Reads Markdown handbooks with front matter and any public pages in `data/sources.yaml`, splits them on headings, and builds the SQLite index. Runs once; `api` waits for it to finish successfully. |
| **api** | FastAPI app with search, ask, handbook reader and feedback endpoints. Logs each question’s outcome so declines can be reviewed later. Health-checked. |
| **web** | nginx serving a framework-free UI (one HTML, one CSS, one JS file, no build step) and proxying `/api`. Strict CSP. |
| **eval** | Runs the evaluation set against the live API and exits non-zero below the threshold. Behind a Compose profile, so it only runs when asked. CI runs it on every push. |

## Try it

**One command** (needs Docker):

```bash
git clone https://github.com/sontrucle/Student-Handbook-Search.git
cd Student-Handbook-Search
docker compose up -d --build       # ingest → api → web
open http://localhost:8080         # the app
open http://localhost:8000/api/docs # interactive API docs
```

**With Claude drafting the answers:**

```bash
cp .env.example .env               # then set ANTHROPIC_API_KEY in .env
docker compose up -d --build api   # the mode pill in the top bar switches to "Claude · grounded"
```

**Everything else:**

```bash
make test       # 33 unit and API tests in a throwaway container
make eval       # tuned evaluation set against the running api
make holdout    # held-out set, reported as-is
make ingest     # re-index after editing data/handbooks or data/sources.yaml
make down       # stop everything
```

| Variable | Default | Meaning |
|---|---|---|
| `ANTHROPIC_API_KEY` | empty | Enables the Claude drafter. Without it the app quotes handbook sentences. |
| `ANTHROPIC_MODEL` | `claude-opus-5-5` | Model used for drafting. |
| `ANTHROPIC_EFFORT` | `medium` | Reasoning effort for drafting. |
| `LLM_MODE` | `auto` | `off` forces extractive mode even with a key. |
| `WEB_PORT` / `API_PORT` | `8080` / `8000` | Host ports. |

If the Claude call fails (network, rate limit, bad key), the answer falls back to quoted sentences and is labelled that way. If Claude’s safety checks decline a request, the API retries it on a fallback model (`fallbacks: "default"`); a final refusal is shown as a decline.

### Adding your own handbook

Drop a Markdown file into `data/handbooks/` and run `make ingest`:

```markdown
---
title: Library Handbook
institution: Your University
slug: library
source_url: https://example.edu/library-rules   # answers link here instead of the in-app reader
updated: 2026-09-01
---

## Borrowing

### Loan periods

Books can be borrowed for 28 days ...
```

Or list a public web page in `data/sources.yaml`; its `<h1>`–`<h4>` headings become sections.

## API

| Method | Path | Returns |
|---|---|---|
| `POST` | `/api/ask` | `answered` with sentences and citations, `declined` with a reason, or `clarify` with options |
| `GET` | `/api/search?q=&handbook=&limit=` | Ranked sections with highlighted snippets |
| `GET` | `/api/handbooks` | Indexed handbooks with section counts |
| `GET` | `/api/handbooks/{slug}` | One handbook, all sections, for the reader |
| `POST` | `/api/feedback` | Thumbs up/down on an answer |
| `GET` | `/api/stats` | Index size, answer mode, outcome counts |

```bash
curl -s localhost:8000/api/ask -H 'content-type: application/json' \
  -d '{"question": "What is the parking fee on campus?"}'
```

```json
{
  "status": "declined",
  "reason": {
    "code": "not_covered",
    "message": "The handbooks touch on related topics, but nothing that answers this question.",
    "detail": "Not found in the handbooks: “parking”."
  },
  "evidence": { "coverage": 0.585, "missing": ["parking"], "covered": ["fee", "campus"] },
  "related": [ { "doc_title": "International & Exchange Students Guide", "label": "Before you arrive › Tuition fees", "url": "/read/international-students#tuition-fees" } ],
  "mode": "extractive",
  "latency_ms": 2
}
```

<sub>Trimmed.</sub>

## Project layout

Python 3.12, FastAPI and SQLite FTS5 on the server; plain HTML, CSS and JavaScript in the browser; Docker Compose to run it.

```
packages/handbook/      the core library, shared by every service
  ingest.py             markdown and html → section chunks → sqlite
  search.py             bm25 retrieval, idf table
  guard.py              evidence and ambiguity checks (before drafting)
  draft.py              claude drafter, extractive drafter
  verify.py             per-sentence citation check (after drafting)
  pipeline.py           ask(): retrieve → check → draft → verify
services/ingest/        one-shot indexing job
services/api/           fastapi app
services/web/           nginx config and the ui (index.html, styles.css, app.js)
services/eval/          evaluation runner
data/handbooks/         sample handbooks (fictional university)
eval/                   tuned and held-out question sets, saved results
tests/                  unit and api tests
```

## Limitations

- **The sample handbooks are fictional.** “Northbridge University” exists so the demo runs offline; point `data/` at real public handbooks to use it for real.
- **Extractive mode quotes, it doesn’t understand.** It can match the right words and still miss what a question is asking (see the held-out miss above).
- **Lexical retrieval.** BM25 plus a synonym list handles most student phrasing in these handbooks, but a question that shares no words with the right section will be declined. That fails safe, but it does fail.
- **The numbers above are extractive mode.** With an API key, run `make eval` again to measure Claude mode on your own handbooks.

---

<sub>A personal project. Sample handbook text is written for this repo and describes no real institution.</sub>
