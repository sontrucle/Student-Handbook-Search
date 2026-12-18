"""Run the evaluation set against the API and report how often the app does the right thing.

The right thing is: answer and cite the expected section, decline when the handbooks
don't support an answer, or ask for clarification when a question is ambiguous.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

import yaml


def ask(api: str, question: str) -> dict:
    req = urllib.request.Request(
        f"{api}/api/ask",
        data=json.dumps({"question": question}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read())


def judge(expect: str, case: dict, r: dict) -> tuple[bool, str]:
    status = r["status"]
    if expect == "answer":
        if status != "answered":
            return False, f"expected an answer, got {status} ({(r.get('reason') or {}).get('code', '')})"
        cited = [c["heading"] for c in r["citations"]]
        if case["cite"] not in cited:
            return False, f"cited {cited}, expected {case['cite']!r}"
        return True, f"cited {case['cite']!r}"
    if expect == "decline":
        if status == "answered":
            return False, "answered a question the handbooks don't support: " + r["answer"][:90]
        return True, status if status == "clarify" else r["reason"]["code"]
    if status != "clarify":
        return False, f"expected a clarifying question, got {status}"
    return True, f"{len(r['options'])} options"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--api", default=os.getenv("API_URL", "http://localhost:8000"))
    ap.add_argument("--cases", default=os.getenv("EVAL_CASES", "eval/questions.yaml"))
    ap.add_argument("--out", default=os.getenv("EVAL_OUT", "eval/results"))
    ap.add_argument("--min-score", type=float, default=float(os.getenv("EVAL_MIN_SCORE", "0.9")))
    args = ap.parse_args()

    cases = yaml.safe_load(Path(args.cases).read_text())
    rows, mode = [], None
    for expect in ("answer", "decline", "clarify"):
        for case in cases.get(expect, []):
            t0 = time.perf_counter()
            r = ask(args.api, case["q"])
            mode = r.get("mode", mode)
            ok, why = judge(expect, case, r)
            rows.append({"expect": expect, "question": case["q"], "status": r["status"], "ok": ok,
                         "why": why, "ms": int((time.perf_counter() - t0) * 1000)})
            print(f"{'✓' if ok else '✗'} [{expect:<7}] {case['q']:<66} {why}")

    def rate(kind: str) -> tuple[int, int]:
        sel = [r for r in rows if r["expect"] == kind]
        return sum(r["ok"] for r in sel), len(sel)

    total_ok = sum(r["ok"] for r in rows)
    unsupported_answered = sum(1 for r in rows if r["expect"] != "answer" and r["status"] == "answered")
    summary = {
        "mode": mode,
        "cases": len(rows),
        "correct": total_ok,
        "score": round(total_ok / len(rows), 3),
        "answered_with_right_source": "%d/%d" % rate("answer"),
        "declined_unsupported": "%d/%d" % rate("decline"),
        "clarified_ambiguous": "%d/%d" % rate("clarify"),
        "unsupported_answers": unsupported_answered,
        "median_ms": sorted(r["ms"] for r in rows)[len(rows) // 2],
    }
    print("\n" + json.dumps(summary, indent=2))

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"eval-{mode}.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2))
    return 0 if summary["score"] >= args.min_score else 1


if __name__ == "__main__":
    sys.exit(main())
