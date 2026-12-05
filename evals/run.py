"""Tamil/Tanglish evaluation harness for the local model.

Why this exists: without a fixed set of prompts there is no way to say
"Tamil got better" — only a feeling. This runner sends each case to the local
engine (Lemonade through ``custom.engine.bridge``), checks simple keyword
expectations, and writes a repeatable report.

Usage::

    python evals/run.py                 # live run against the local engine
    python evals/run.py --limit 4       # quick subset
    python evals/run.py --offline       # scoring self-test, no engine call
    python evals/run.py --case ta-math-small --show

Outputs ``evals/last_run.json`` and ``evals/report.md``. Nothing leaves the
laptop: the engine is local, and the report is a local file.

Scoring is intentionally simple and honest: keyword matches only. A pass does
not prove fluency — it proves the model produced the expected fact or word.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = Path(__file__).with_name("tamil_tanglish.jsonl")
REPORT_PATH = Path(__file__).with_name("report.md")
LAST_RUN_PATH = Path(__file__).with_name("last_run.json")

_WS_RE = re.compile(r"\s+")


def normalise(text: str) -> str:
    """Lowercase, collapse whitespace, drop surrounding punctuation noise."""
    return _WS_RE.sub(" ", str(text or "").strip().lower())


def load_cases(path: Path | None = None) -> list[dict]:
    cases: list[dict] = []
    with open(path or CASES_PATH, "r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                case = json.loads(line)
            except ValueError as exc:
                raise ValueError(f"{path or CASES_PATH}:{line_number}: {exc}") from exc
            if "id" not in case or "input" not in case:
                raise ValueError(f"{path or CASES_PATH}:{line_number}: missing id/input")
            cases.append(case)
    return cases


def score(case: dict, output: str) -> tuple[bool, str]:
    """Return ``(passed, reason)`` using ``expect_any`` / ``expect_all``."""
    text = normalise(output)
    if not text:
        return False, "empty answer"

    expected_all = [normalise(item) for item in case.get("expect_all", [])]
    missing = [item for item in expected_all if item not in text]
    if missing:
        return False, "missing: " + ", ".join(missing)

    expected_any = [normalise(item) for item in case.get("expect_any", [])]
    if expected_any and not any(item in text for item in expected_any):
        return False, "none of: " + ", ".join(expected_any)

    forbidden = [normalise(item) for item in case.get("expect_none", [])]
    found = [item for item in forbidden if item in text]
    if found:
        return False, "forbidden: " + ", ".join(found)

    return True, "matched"


def run_cases(
    cases: list[dict],
    engine: Callable[[str], str],
    limit: int | None = None,
) -> dict:
    """Run every case through ``engine`` and collect results."""
    selected = cases[:limit] if limit else cases
    results: list[dict] = []
    for case in selected:
        started = time.perf_counter()
        error = ""
        try:
            output = engine(case["input"])
        except Exception as exc:  # noqa: BLE001 - report, never crash the run
            output = ""
            error = f"{type(exc).__name__}: {exc}"
        elapsed = time.perf_counter() - started
        passed, reason = score(case, output)
        if error:
            passed, reason = False, error
        results.append(
            {
                "id": case.get("id"),
                "category": case.get("category", "general"),
                "input": case["input"],
                "output": output,
                "passed": passed,
                "reason": reason,
                "seconds": round(elapsed, 2),
            }
        )

    by_category: dict[str, dict[str, int]] = {}
    for result in results:
        bucket = by_category.setdefault(result["category"], {"passed": 0, "total": 0})
        bucket["total"] += 1
        bucket["passed"] += int(result["passed"])

    passed = sum(int(result["passed"]) for result in results)
    total = len(results)
    return {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "passed": passed,
        "total": total,
        "accuracy": round(passed / total, 3) if total else 0.0,
        "avg_seconds": round(
            sum(result["seconds"] for result in results) / total, 2
        ) if total else 0.0,
        "by_category": by_category,
        "results": results,
    }


def live_engine() -> Callable[[str], str]:
    """Load the local engine bridge lazily (never imported for --offline)."""
    os.environ.setdefault("MAYA_AI_HOME", str(ROOT / "MAYA AI"))
    sys.path.insert(0, str(ROOT / "JARVIS"))

    from custom.engine.bridge import bridge  # noqa: PLC0415

    def ask(prompt: str) -> str:
        return bridge.chat(
            [
                {"role": "system", "content": "Answer briefly and accurately."},
                {"role": "user", "content": prompt},
            ],
            stream=False,
        )

    return ask


def fake_engine(prompt: str) -> str:
    """Deterministic stand-in used by ``--offline`` (scoring self-test)."""
    return "vanakkam"


def write_report(summary: dict, path: Path | None = None) -> Path:
    target = path or REPORT_PATH
    lines = [
        "# Tamil / Tanglish eval report",
        "",
        f"- run: {summary['ts']}",
        f"- score: **{summary['passed']}/{summary['total']}** "
        f"({summary['accuracy'] * 100:.0f}%)",
        f"- avg latency: {summary['avg_seconds']} s",
        "",
        "| case | category | result | note |",
        "|---|---|---|---|",
    ]
    for result in summary["results"]:
        mark = "PASS" if result["passed"] else "FAIL"
        note = result["reason"].replace("|", "\\|")[:80]
        lines.append(
            f"| {result['id']} | {result['category']} | {mark} | {note} |"
        )
    lines += ["", "## Answers", ""]
    for result in summary["results"]:
        answer = result["output"].replace("\n", " ")[:300] or "(empty)"
        lines.append(f"- **{result['id']}**: {answer}")
    lines.append("")
    target.write_text("\n".join(lines), encoding="utf-8")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Tamil/Tanglish eval runner")
    parser.add_argument("--limit", type=int, default=None, help="Only N cases")
    parser.add_argument("--case", default=None, help="Run one case id")
    parser.add_argument("--show", action="store_true", help="Print each answer")
    parser.add_argument("--offline", action="store_true", help="Fake engine (self-test)")
    parser.add_argument("--json", default=None, help="Write summary JSON here")
    args = parser.parse_args(argv)

    cases = load_cases()
    if args.case:
        cases = [case for case in cases if case["id"] == args.case]
        if not cases:
            print(f"No case with id {args.case!r}", file=sys.stderr)
            return 2

    engine = fake_engine if args.offline else live_engine()
    summary = run_cases(cases, engine, limit=args.limit)

    if args.show:
        for result in summary["results"]:
            print(f"[{'PASS' if result['passed'] else 'FAIL'}] {result['id']}: {result['output']}")

    print(
        f"{summary['passed']}/{summary['total']} passed "
        f"({summary['accuracy'] * 100:.0f}%), avg {summary['avg_seconds']}s"
    )
    for category, bucket in summary["by_category"].items():
        print(f"  {category}: {bucket['passed']}/{bucket['total']}")

    LAST_RUN_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    report = write_report(summary)
    print(f"report: {report}")

    if args.json:
        Path(args.json).write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
