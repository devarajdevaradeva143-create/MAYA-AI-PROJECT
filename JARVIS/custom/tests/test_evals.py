"""Tests for the Tamil/Tanglish eval harness (no engine calls)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _load_runner():
    path = ROOT / "evals" / "run.py"
    spec = importlib.util.spec_from_file_location("maya_evals_run", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def runner():
    return _load_runner()


def test_dataset_loads_and_has_required_fields(runner) -> None:
    cases = runner.load_cases()
    assert len(cases) >= 10
    ids = [case["id"] for case in cases]
    assert len(ids) == len(set(ids))
    for case in cases:
        assert case.get("expect_any") or case.get("expect_all")


def test_score_any_match(runner) -> None:
    case = {"expect_any": ["நன்றி", "thank"]}
    assert runner.score(case, "Thank you!")[0] is True
    passed, reason = runner.score(case, "no idea")
    assert passed is False
    assert "none of" in reason


def test_score_all_match(runner) -> None:
    case = {"expect_all": ["அ", "ஆ"]}
    assert runner.score(case, "அ, ஆ")[0] is True
    passed, reason = runner.score(case, "அ மட்டும்")
    assert passed is False
    assert "missing" in reason


def test_score_rejects_forbidden_text(runner) -> None:
    case = {"expect_any": ["ok"], "expect_none": ["error"]}
    passed, reason = runner.score(case, "ok but error")
    assert passed is False
    assert "forbidden" in reason


def test_empty_answer_fails(runner) -> None:
    passed, reason = runner.score({"expect_any": ["x"]}, "   ")
    assert passed is False
    assert reason == "empty answer"


def test_run_cases_aggregates_categories(runner) -> None:
    cases = [
        {"id": "a", "category": "tamil", "input": "q1", "expect_any": ["yes"]},
        {"id": "b", "category": "tamil", "input": "q2", "expect_any": ["yes"]},
        {"id": "c", "category": "tanglish", "input": "q3", "expect_any": ["yes"]},
    ]

    summary = runner.run_cases(cases, lambda prompt: "yes")

    assert summary["passed"] == 3
    assert summary["total"] == 3
    assert summary["accuracy"] == 1.0
    assert summary["by_category"]["tamil"] == {"passed": 2, "total": 2}


def test_engine_errors_are_reported_not_raised(runner) -> None:
    def boom(prompt: str) -> str:
        raise RuntimeError("engine down")

    summary = runner.run_cases(
        [{"id": "x", "input": "q", "expect_any": ["ok"]}], boom
    )
    assert summary["passed"] == 0
    assert "engine down" in summary["results"][0]["reason"]


def test_limit_applies(runner) -> None:
    cases = [{"id": str(index), "input": "q", "expect_any": ["yes"]} for index in range(5)]
    summary = runner.run_cases(cases, lambda prompt: "yes", limit=2)
    assert summary["total"] == 2


def test_report_contains_every_case(runner, tmp_path) -> None:
    summary = runner.run_cases(
        [{"id": "a", "category": "tamil", "input": "q", "expect_any": ["yes"]}],
        lambda prompt: "yes",
    )
    report = runner.write_report(summary, path=tmp_path / "report.md")
    text = report.read_text(encoding="utf-8")
    assert "Tamil / Tanglish eval report" in text
    assert "| a | tamil | PASS |" in text
