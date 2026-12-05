"""Local expense tracker tests."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import expenses


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    path = tmp_path / "expenses.json"
    monkeypatch.setenv(expenses.ENV_EXPENSE_STORE, str(path))
    return path


def test_add_expense_defaults(store) -> None:
    entry = expenses.add_expense(120.456, note="lunch")
    assert entry["amount"] == 120.46
    assert entry["category"] == "misc"
    assert entry["note"] == "lunch"
    assert len(entry["date"]) == 10
    assert json.loads(store.read_text(encoding="utf-8"))["expenses"][0]["amount"] == 120.46


def test_amount_parsing_accepts_commas_and_strings(store) -> None:
    assert expenses.add_expense("1,250.5", "bills")["amount"] == 1250.5


@pytest.mark.parametrize("bad", ["0", "-3", "abc", "", "2000000"])
def test_invalid_amounts_are_rejected(store, bad) -> None:
    with pytest.raises(ValueError):
        expenses.add_expense(bad)


def test_invalid_date_is_rejected(store) -> None:
    with pytest.raises(ValueError):
        expenses.add_expense(10, day="04-12-2026")


def test_list_filters_by_month(store) -> None:
    expenses.add_expense(10, "food", day="2026-11-30")
    expenses.add_expense(20, "food", day="2026-12-01")
    expenses.add_expense(5, "travel", day="2026-12-02")

    december = expenses.list_expenses(month="2026-12")
    assert [item["amount"] for item in december] == [20.0, 5.0]
    assert len(expenses.list_expenses()) == 3


def test_summary_totals_and_ordering(store) -> None:
    expenses.add_expense(10, "food", day="2026-12-01")
    expenses.add_expense(15, "food", day="2026-12-02")
    expenses.add_expense(100, "rent", day="2026-12-03")

    data = expenses.summary(month="2026-12")
    assert data["count"] == 3
    assert data["total"] == 125.0
    assert list(data["by_category"].items())[0] == ("rent", 100.0)
    assert data["by_category"]["food"] == 25.0


def test_empty_summary(store) -> None:
    data = expenses.summary()
    assert data == {"month": None, "count": 0, "total": 0.0, "by_category": {}}


def test_corrupt_store_reads_empty(store) -> None:
    store.write_text("{not json", encoding="utf-8")
    assert expenses.list_expenses() == []


def test_cli_add_list_and_summary(store) -> None:
    runner = CliRunner()

    result = runner.invoke(cli.main, ["expense", "add", "42.5", "-c", "food", "-n", "tea"])
    assert result.exit_code == 0, result.output

    result = runner.invoke(cli.main, ["expense", "list"])
    assert result.exit_code == 0
    assert "food" in result.output and "42.50" in result.output

    result = runner.invoke(cli.main, ["expense", "summary"])
    assert result.exit_code == 0
    assert "total 42.50" in result.output


def test_cli_rejects_bad_amount(store) -> None:
    result = CliRunner().invoke(cli.main, ["expense", "add", "abc"])
    assert result.exit_code != 0
    assert "not a number" in result.output
