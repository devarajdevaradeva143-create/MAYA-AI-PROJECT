"""Birthday reminder tests (offline, isolated store)."""

from __future__ import annotations

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import birthdays


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    path = tmp_path / "birthdays.json"
    monkeypatch.setenv(birthdays.ENV_BIRTHDAYS_STORE, str(path))
    return path


def test_normalize_date_formats() -> None:
    assert birthdays.normalize_date("1970-05-10") == "1970-05-10"
    assert birthdays.normalize_date("5-9") == "05-09"
    assert birthdays.normalize_date("02-29") == "02-29"
    with pytest.raises(ValueError):
        birthdays.normalize_date("31-12-2000")
    with pytest.raises(ValueError):
        birthdays.normalize_date("02-30")
    with pytest.raises(ValueError):
        birthdays.normalize_date("")


def test_add_list_and_duplicate_rules(store) -> None:
    birthdays.add_birthday("Amma", "1970-05-10", note="call in morning")
    # Same name with a different date is allowed.
    birthdays.add_birthday("Amma", "12-25")
    entries = birthdays.list_birthdays()
    assert [(e["name"], e["date"]) for e in entries] == [
        ("Amma", "1970-05-10"),
        ("Amma", "12-25"),
    ]
    with pytest.raises(ValueError, match="already exists"):
        birthdays.add_birthday("amma", "1970-05-10")


def test_future_birth_date_rejected(store) -> None:
    with pytest.raises(ValueError, match="future"):
        birthdays.add_birthday("Future", "2999-01-01")


def test_upcoming_sorting_and_window(store) -> None:
    birthdays.add_birthday("Late", "2026-01-15")
    birthdays.add_birthday("Soon", "12-20")
    birthdays.add_birthday("Today", "1990-12-19")
    items = birthdays.upcoming_birthdays(days=30, today="2026-12-19")
    assert [item["name"] for item in items] == ["Today", "Soon", "Late"]
    assert items[0]["days_until"] == 0 and items[0]["today"] is True
    assert items[0]["age"] == 36
    assert items[1]["days_until"] == 1 and items[1]["age"] is None
    assert items[2]["days_until"] == 27
    assert [item["name"] for item in birthdays.upcoming_birthdays(3, today="2026-12-19")] == [
        "Today",
        "Soon",
    ]


def test_year_rollover(store) -> None:
    birthdays.add_birthday("New Year", "01-01")
    items = birthdays.upcoming_birthdays(days=5, today="2026-12-29")
    assert len(items) == 1
    assert items[0]["next_date"] == "2027-01-01"
    assert items[0]["days_until"] == 3


def test_feb_29_falls_back_to_feb_28(store) -> None:
    birthdays.add_birthday("Leap", "2000-02-29")
    items = birthdays.upcoming_birthdays(days=5, today="2027-02-25")
    assert items[0]["next_date"] == "2027-02-28"
    assert items[0]["days_until"] == 3
    leap = birthdays.upcoming_birthdays(days=5, today="2028-02-25")
    assert leap[0]["next_date"] == "2028-02-29"


def test_remove_requires_unique_name_or_id(store) -> None:
    first = birthdays.add_birthday("Amma", "1970-05-10")
    birthdays.add_birthday("Amma", "12-25")
    with pytest.raises(ValueError, match="multiple birthdays"):
        birthdays.remove_birthday("Amma")
    removed = birthdays.remove_birthday(first["id"])
    assert removed["id"] == first["id"]
    rest = birthdays.list_birthdays()
    assert len(rest) == 1 and rest[0]["date"] == "12-25"
    with pytest.raises(ValueError, match="not found"):
        birthdays.remove_birthday("Nobody")


def test_corrupt_store_reads_empty(store) -> None:
    store.write_text("not json", encoding="utf-8")
    assert birthdays.list_birthdays() == []
    assert birthdays.upcoming_birthdays() == []


def test_cli_add_list_upcoming_remove(store) -> None:
    runner = CliRunner()
    result = runner.invoke(cli.main, ["birthday", "add", "Amma", "1970-05-10", "--note", "call"])
    assert result.exit_code == 0, result.output
    assert "Birthday added: Amma (1970-05-10)" in result.output

    result = runner.invoke(cli.main, ["birthday", "list"])
    assert result.exit_code == 0, result.output
    assert "Amma" in result.output and "1970-05-10" in result.output

    result = runner.invoke(cli.main, ["birthday", "upcoming", "--days", "30"])
    assert result.exit_code == 0, result.output

    result = runner.invoke(cli.main, ["birthday", "remove", "Amma", "--yes"])
    assert result.exit_code == 0, result.output
    assert "Birthday removed: Amma" in result.output

    result = runner.invoke(cli.main, ["birthday", "list"])
    assert result.exit_code == 0
    assert "No birthdays saved." in result.output


def test_cli_errors_and_remove_cancel(store) -> None:
    runner = CliRunner()
    result = runner.invoke(cli.main, ["birthday", "add", "Amma", "bad-date"])
    assert result.exit_code != 0
    assert "date must be" in result.output

    runner.invoke(cli.main, ["birthday", "add", "Amma", "1970-05-10"])
    result = runner.invoke(cli.main, ["birthday", "remove", "Amma"], input="n\n")
    assert result.exit_code == 0
    assert "Cancelled" in result.output
    assert len(birthdays.list_birthdays()) == 1
