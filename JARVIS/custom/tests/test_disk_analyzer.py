"""Disk space analyzer tests (read-only, temp folders only)."""

from __future__ import annotations

import json
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import disk_analyzer


def _make(path: Path, size: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    return path


def test_scan_large_files_threshold_order_and_top(tmp_path) -> None:
    _make(tmp_path / "big.bin", 3 * 1024)
    _make(tmp_path / "sub" / "mid.bin", 2 * 1024)
    _make(tmp_path / "small.txt", 100)
    report = disk_analyzer.scan_large_files(tmp_path, min_mb=0.001, top=10)
    assert report["scanned_files"] == 3
    assert report["match_count"] == 2
    assert report["matched_bytes"] == 5 * 1024
    assert [Path(item["path"]).name for item in report["matches"]] == ["big.bin", "mid.bin"]
    assert report["matches"][0]["size_bytes"] == 3 * 1024

    limited = disk_analyzer.scan_large_files(tmp_path, min_mb=0.001, top=1)
    assert limited["shown"] == 1
    assert limited["match_count"] == 2
    assert Path(limited["matches"][0]["path"]).name == "big.bin"

    none = disk_analyzer.scan_large_files(tmp_path, min_mb=100, top=10)
    assert none["matches"] == [] and none["match_count"] == 0


def test_scan_large_files_tie_break_by_path(tmp_path) -> None:
    _make(tmp_path / "b.bin", 2048)
    _make(tmp_path / "a.bin", 2048)
    report = disk_analyzer.scan_large_files(tmp_path, min_mb=0.001, top=10)
    assert [Path(item["path"]).name for item in report["matches"]] == ["a.bin", "b.bin"]


def test_scan_validation_errors(tmp_path) -> None:
    with pytest.raises(ValueError, match="folder not found"):
        disk_analyzer.scan_large_files(tmp_path / "missing")
    file_path = _make(tmp_path / "afile.txt", 1)
    with pytest.raises(ValueError, match="not a folder"):
        disk_analyzer.scan_large_files(file_path)
    with pytest.raises(ValueError, match="min_mb"):
        disk_analyzer.scan_large_files(tmp_path, min_mb=-1)
    with pytest.raises(ValueError, match="top"):
        disk_analyzer.scan_large_files(tmp_path, top=0)


def test_scan_folder_totals_sorted_and_limited(tmp_path) -> None:
    _make(tmp_path / "Alpha" / "one.bin", 2048)
    _make(tmp_path / "Alpha" / "nested" / "two.bin", 1024)
    _make(tmp_path / "Beta" / "one.bin", 1500)
    _make(tmp_path / "loose.txt", 500)

    report = disk_analyzer.scan_folder_totals(tmp_path, top=10)
    assert report["folder_count"] == 2
    assert [item["name"] for item in report["folders"]] == ["Alpha", "Beta"]
    assert report["folders"][0]["size_bytes"] == 3072
    assert report["folders"][0]["files"] == 2
    assert report["loose_files"] == 1 and report["loose_bytes"] == 500
    assert report["total_bytes"] == 3072 + 1500 + 500

    top_only = disk_analyzer.scan_folder_totals(tmp_path, top=1)
    assert [item["name"] for item in top_only["folders"]] == ["Alpha"]
    assert top_only["folder_count"] == 2


def test_scan_folder_totals_empty_folder(tmp_path) -> None:
    report = disk_analyzer.scan_folder_totals(tmp_path)
    assert report["folders"] == [] and report["total_bytes"] == 0


def test_unreadable_folder_is_tolerated(tmp_path, monkeypatch) -> None:
    _make(tmp_path / "locked" / "hidden.bin", 2048)
    _make(tmp_path / "open" / "file.bin", 1024)
    real_scandir = disk_analyzer.os.scandir

    def fake_scandir(path):
        if Path(path).name == "locked":
            raise PermissionError("denied")
        return real_scandir(path)

    monkeypatch.setattr(disk_analyzer.os, "scandir", fake_scandir)
    large = disk_analyzer.scan_large_files(tmp_path, min_mb=0)
    assert [Path(item["path"]).name for item in large["matches"]] == ["file.bin"]
    assert large["errors"] >= 1

    totals = disk_analyzer.scan_folder_totals(tmp_path)
    by_name = {item["name"]: item for item in totals["folders"]}
    assert by_name["locked"]["size_bytes"] == 0
    assert by_name["open"]["size_bytes"] == 1024
    assert totals["errors"] >= 1


def test_should_skip_symlink_and_reparse_entries() -> None:
    class FakeEntry:
        def __init__(self, symlink=False, attrs=0):
            self._symlink = symlink
            self._attrs = attrs

        def is_symlink(self):
            return self._symlink

        def stat(self, follow_symlinks=False):
            return SimpleNamespace(st_file_attributes=self._attrs, st_size=10)

    assert disk_analyzer._should_skip(FakeEntry(symlink=True)) is True
    assert (
        disk_analyzer._should_skip(
            FakeEntry(attrs=getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))
        )
        is True
    )
    assert disk_analyzer._should_skip(FakeEntry()) is False


def test_cli_bigfiles_json_text_and_folders(tmp_path) -> None:
    _make(tmp_path / "big.bin", 3 * 1024)
    _make(tmp_path / "Photos" / "pic.bin", 2 * 1024)
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        ["monitor", "bigfiles", str(tmp_path), "--min-mb", "0.001", "--json"],
    )
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert [Path(item["path"]).name for item in data["matches"]] == ["big.bin", "pic.bin"]

    result = runner.invoke(
        cli.main, ["monitor", "bigfiles", str(tmp_path), "--min-mb", "0.001"]
    )
    assert result.exit_code == 0, result.output
    assert "Large files" in result.output and "big.bin" in result.output

    result = runner.invoke(
        cli.main, ["monitor", "bigfiles", str(tmp_path), "--folders"]
    )
    assert result.exit_code == 0, result.output
    assert "Folder totals" in result.output and "Photos" in result.output

    result = runner.invoke(
        cli.main, ["monitor", "bigfiles", str(tmp_path / "missing")]
    )
    assert result.exit_code != 0
    assert "folder not found" in result.output
