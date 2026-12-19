"""Smart file organizer tests (temp folders, isolated undo store)."""

from __future__ import annotations

import stat
from pathlib import Path
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import file_organizer


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    path = tmp_path / "state" / "organizer_runs.json"
    monkeypatch.setenv(file_organizer.ENV_ORGANIZER_STORE, str(path))
    return path


@pytest.fixture()
def work(tmp_path):
    folder = tmp_path / "work"
    folder.mkdir()
    return folder


def _make(path: Path, content: bytes = b"data") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


@pytest.mark.parametrize(
    ("name", "category"),
    [
        ("photo.JPG", "Images"),
        ("report.pdf", "Documents"),
        ("clip.mp4", "Videos"),
        ("song.mp3", "Audio"),
        ("backup.zip", "Archives"),
        ("setup.exe", "Installers"),
        ("script.py", "Code"),
        ("README", "Other"),
        ("weird.xyz", "Other"),
    ],
)
def test_category_mapping(name, category) -> None:
    assert file_organizer.category_for_filename(name) == category


def test_skip_reason_hidden_system_reparse_symlink_and_in_progress() -> None:
    hidden = SimpleNamespace(
        st_file_attributes=getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0x2)
    )
    system = SimpleNamespace(
        st_file_attributes=getattr(stat, "FILE_ATTRIBUTE_SYSTEM", 0x4)
    )
    reparse = SimpleNamespace(
        st_file_attributes=getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )
    normal = SimpleNamespace(st_file_attributes=0)
    assert file_organizer._skip_reason("a.txt", normal) is None
    assert file_organizer._skip_reason(".secret", normal) == "hidden"
    assert file_organizer._skip_reason("a.txt", hidden) == "hidden"
    assert file_organizer._skip_reason("a.txt", system) == "hidden"
    assert file_organizer._skip_reason("a.txt", reparse) == "reparse"
    assert file_organizer._skip_reason("a.txt", normal, is_symlink=True) == "symlink"
    assert file_organizer._skip_reason("movie.mp4.crdownload", normal) == "in-progress"


def test_build_plan_is_dry_run_and_skips(tmp_path) -> None:
    _make(tmp_path / "photo.JPG")
    _make(tmp_path / "report.pdf")
    _make(tmp_path / "song.mp3")
    _make(tmp_path / "unknown.xyz")
    _make(tmp_path / "download.crdownload")
    _make(tmp_path / ".hidden")
    _make(tmp_path / "sub" / "nested.txt")

    plan = file_organizer.build_organize_plan(tmp_path)
    assert plan["total_files"] == 4
    assert plan["counts"] == {
        "Images": 1,
        "Documents": 1,
        "Audio": 1,
        "Other": 1,
    }
    assert plan["skipped"] == {"hidden": 1, "in-progress": 1}
    assert [Path(item["src"]).name for item in plan["moves"]] == [
        "photo.JPG",
        "report.pdf",
        "song.mp3",
        "unknown.xyz",
    ]
    assert (tmp_path / "photo.JPG").is_file()
    assert not (tmp_path / "Images").exists()
    assert (tmp_path / "sub" / "nested.txt").is_file()


def test_plan_conflict_safe_names(tmp_path) -> None:
    _make(tmp_path / "photo.JPG")
    _make(tmp_path / "Images" / "photo.JPG", b"existing")
    plan = file_organizer.build_organize_plan(tmp_path)
    assert Path(plan["moves"][0]["dest"]).name == "photo (1).JPG"


def test_apply_moves_and_undo_roundtrip(tmp_path) -> None:
    _make(tmp_path / "photo.JPG", b"img")
    _make(tmp_path / "report.pdf", b"doc")
    result = file_organizer.apply_organize_plan(tmp_path)
    assert result["count"] == 2
    assert result["failed"] == []
    assert result["undo_saved"] is True
    assert (tmp_path / "Images" / "photo.JPG").is_file()
    assert (tmp_path / "Documents" / "report.pdf").is_file()
    assert not (tmp_path / "photo.JPG").exists()
    run = file_organizer.last_organize_run()
    assert run and run["id"] == result["run_id"] and len(run["moved"]) == 2

    undone = file_organizer.undo_last_organize()
    assert undone["ok"] is True
    assert undone["count"] == 2 and undone["skipped_count"] == 0
    assert (tmp_path / "photo.JPG").is_file()
    assert (tmp_path / "report.pdf").is_file()
    assert file_organizer.last_organize_run() is None
    again = file_organizer.undo_last_organize()
    assert again["ok"] is False and "No organize run" in again["error"]


def test_undo_reports_conflicts_and_keeps_remaining(tmp_path) -> None:
    _make(tmp_path / "a.txt", b"a")
    _make(tmp_path / "b.txt", b"b")
    result = file_organizer.apply_organize_plan(tmp_path)
    assert result["count"] == 2
    _make(tmp_path / "a.txt", b"new file")

    undone = file_organizer.undo_last_organize()
    assert undone["ok"] is True
    assert undone["count"] == 1
    assert undone["skipped_count"] == 1
    assert undone["remaining"] == 1
    assert undone["skipped"][0]["reason"] == "original path already exists"
    assert (tmp_path / "a.txt").read_bytes() == b"new file"
    assert (tmp_path / "b.txt").is_file()
    assert file_organizer.last_organize_run() is not None

    # Removing the conflicting file allows the remaining undo to finish.
    (tmp_path / "a.txt").unlink()
    final = file_organizer.undo_last_organize()
    assert final["count"] == 1 and final["skipped_count"] == 0
    assert file_organizer.last_organize_run() is None


def test_apply_empty_plan_and_validation(tmp_path) -> None:
    result = file_organizer.apply_organize_plan(tmp_path)
    assert result["count"] == 0 and result["run_id"] is None
    assert result["undo_saved"] is True
    with pytest.raises(ValueError, match="folder not found"):
        file_organizer.build_organize_plan(tmp_path / "missing")
    file_path = _make(tmp_path / "file.txt", b"x")
    with pytest.raises(ValueError, match="not a folder"):
        file_organizer.build_organize_plan(file_path)


def test_corrupt_run_log_is_ignored(work, store) -> None:
    _make(work / "a.txt")
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text("not json", encoding="utf-8")
    assert file_organizer.last_organize_run() is None
    result = file_organizer.apply_organize_plan(work)
    assert result["count"] == 1
    assert file_organizer.last_organize_run() is not None


def test_cli_plan_apply_last_undo(work) -> None:
    _make(work / "photo.JPG")
    _make(work / "report.pdf")
    runner = CliRunner()

    result = runner.invoke(cli.main, ["organize", "plan", str(work)])
    assert result.exit_code == 0, result.output
    assert "Organize plan for" in result.output
    assert "Images" in result.output and "Documents" in result.output
    assert (work / "photo.JPG").is_file()

    result = runner.invoke(cli.main, ["organize", "apply", str(work)], input="n\n")
    assert result.exit_code == 0 and "Cancelled" in result.output
    assert (work / "photo.JPG").is_file()

    result = runner.invoke(cli.main, ["organize", "apply", str(work), "--yes"])
    assert result.exit_code == 0, result.output
    assert "Moved 2 file(s)" in result.output
    assert (work / "Images" / "photo.JPG").is_file()

    result = runner.invoke(cli.main, ["organize", "last"])
    assert result.exit_code == 0, result.output
    assert "Last organize run" in result.output and "photo.JPG" in result.output

    result = runner.invoke(cli.main, ["organize", "undo"], input="n\n")
    assert result.exit_code == 0 and "Cancelled" in result.output
    result = runner.invoke(cli.main, ["organize", "undo", "--yes"])
    assert result.exit_code == 0, result.output
    assert "Restored 2 file(s)" in result.output
    assert (work / "photo.JPG").is_file()

    result = runner.invoke(cli.main, ["organize", "undo", "--yes"])
    assert result.exit_code == 0 and "No organize run" in result.output


def test_cli_apply_empty_and_errors(work) -> None:
    runner = CliRunner()
    result = runner.invoke(cli.main, ["organize", "apply", str(work), "--yes"])
    assert result.exit_code == 0 and "Nothing to organize." in result.output
    result = runner.invoke(cli.main, ["organize", "plan", str(work / "missing")])
    assert result.exit_code != 0 and "folder not found" in result.output
    result = runner.invoke(cli.main, ["organize", "last"])
    assert result.exit_code == 0 and "No organize runs" in result.output
