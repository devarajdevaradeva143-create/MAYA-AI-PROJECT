"""Habit tracker tests (offline, isolated store)."""

from __future__ import annotations

from datetime import date

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import habits


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    path = tmp_path / "habits.json"
    monkeypatch.setenv(habits.ENV_HABITS_STORE, str(path))
    return path


def test_add_and_list_habit(store) -> None:
    created = habits.add_habit("Workout")
    assert created["name"] == "Workout"
    assert created["done"] == []
    items = habits.list_habits(today="2026-12-19")
    assert [item["name"] for item in items] == ["Workout"]
    assert items[0]["done_today"] is False
    assert items[0]["streak"] == 0


def test_duplicate_habit_rejected_case_insensitive(store) -> None:
    habits.add_habit("Read")
    with pytest.raises(ValueError, match="already exists"):
        habits.add_habit("  read ")


@pytest.mark.parametrize("bad", ["", "   "])
def test_empty_habit_name_rejected(store, bad) -> None:
    with pytest.raises(ValueError):
        habits.add_habit(bad)


def test_mark_done_is_idempotent_and_undo_works(store) -> None:
    habits.add_habit("Workout")
    first = habits.mark_done("workout", "2026-12-19")
    assert first["added"] is True
    assert first["streak"] == 1
    second = habits.mark_done("Workout", "2026-12-19")
    assert second["added"] is False
    assert second["done_count"] == 1

    undone = habits.undo_done("Workout", "2026-12-19")
    assert undone["removed"] is True
    assert undone["done_count"] == 0
    again = habits.undo_done("Workout", "2026-12-19")
    assert again["removed"] is False


def test_invalid_date_and_missing_habit(store) -> None:
    habits.add_habit("Walk")
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        habits.mark_done("Walk", "19-12-2026")
    with pytest.raises(ValueError, match="not found"):
        habits.mark_done("Dance", "2026-12-19")


def test_streak_counts_back_from_today_or_yesterday(store) -> None:
    habits.add_habit("Walk")
    for day in ("2026-12-16", "2026-12-17", "2026-12-18"):
        habits.mark_done("Walk", day)
    # Not done today, but yesterday was done -> streak still alive.
    view = habits.list_habits(today="2026-12-19")[0]
    assert view["streak"] == 3
    assert view["best_streak"] == 3
    assert view["done_today"] is False

    habits.mark_done("Walk", "2026-12-19")
    view = habits.list_habits(today="2026-12-19")[0]
    assert view["streak"] == 4
    assert view["done_today"] is True
    assert view["last_7_days_done"] == 4

    # A missed day breaks the current streak but best streak is kept.
    view = habits.list_habits(today="2026-12-21")[0]
    assert view["streak"] == 0
    assert view["best_streak"] == 4


def test_aggregate_stats_and_seven_day_percent(store) -> None:
    habits.add_habit("Workout")
    habits.add_habit("Read")
    habits.mark_done("Workout", "2026-12-18")
    habits.mark_done("Workout", "2026-12-19")
    habits.mark_done("Read", "2026-12-19")
    stats = habits.habit_stats(today="2026-12-19")
    assert stats["habits"] == 2
    assert stats["done_today"] == 2
    assert stats["today_percent"] == 100.0
    assert len(stats["week"]) == 7
    assert stats["last_7_days_done"] == 3
    assert stats["last_7_days_percent"] == round(3 / 14 * 100, 1)
    assert stats["best_streak"] == 2

    single = habits.habit_stats("Workout", today="2026-12-19")
    assert single["name"] == "Workout"
    assert single["streak"] == 2


def test_corrupt_store_reads_empty(store) -> None:
    store.write_text("{not json", encoding="utf-8")
    assert habits.list_habits() == []
    assert habits.habit_stats()["habits"] == 0


def test_remove_habit(store) -> None:
    habits.add_habit("Read")
    removed = habits.remove_habit("read")
    assert removed["name"] == "Read"
    assert habits.list_habits() == []
    with pytest.raises(ValueError, match="not found"):
        habits.remove_habit("Read")


def test_cli_add_list_done_undo_stats_remove(store) -> None:
    today = date.today().isoformat()
    runner = CliRunner()
    result = runner.invoke(cli.main, ["habit", "add", "Workout"])
    assert result.exit_code == 0, result.output
    assert "Habit added: Workout" in result.output

    result = runner.invoke(cli.main, ["habit", "done", "Workout", "--date", today])
    assert result.exit_code == 0, result.output
    assert f"Marked 'Workout' done on {today}" in result.output

    result = runner.invoke(cli.main, ["habit", "list"])
    assert result.exit_code == 0, result.output
    assert "Workout" in result.output and "[x]" in result.output

    result = runner.invoke(cli.main, ["habit", "stats"])
    assert result.exit_code == 0, result.output
    assert "Habits: 1" in result.output

    result = runner.invoke(cli.main, ["habit", "undo", "Workout", "--date", today])
    assert result.exit_code == 0, result.output
    assert f"Undid 'Workout' for {today}" in result.output

    result = runner.invoke(cli.main, ["habit", "remove", "Workout", "--yes"])
    assert result.exit_code == 0, result.output
    assert "Habit removed: Workout" in result.output


def test_cli_remove_confirm_and_errors(store) -> None:
    runner = CliRunner()
    runner.invoke(cli.main, ["habit", "add", "Read"])
    result = runner.invoke(cli.main, ["habit", "remove", "Read"], input="n\n")
    assert result.exit_code == 0
    assert "Cancelled" in result.output
    assert len(habits.list_habits()) == 1

    result = runner.invoke(cli.main, ["habit", "done", "Missing"])
    assert result.exit_code != 0
    assert "not found" in result.output

    result = runner.invoke(cli.main, ["habit", "add", "Read"])
    assert result.exit_code != 0
    assert "already exists" in result.output
