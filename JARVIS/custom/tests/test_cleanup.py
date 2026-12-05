"""Tests for Maya AI PC cleanup tools."""

import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from custom.tools import cleanup


def _make_cache(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    cache.mkdir()
    monkeypatch.setattr(cleanup, "junk_locations", lambda: {"test_cache": cache})
    return cache


def _write(path, content=b"x" * 10, age_hours=48):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    old = time.time() - age_hours * 3600
    os.utime(path, (old, old))
    return path


def test_scan_counts_only_old_files(tmp_path, monkeypatch):
    """Files newer than the age cutoff are left out of the scan."""
    cache = _make_cache(tmp_path, monkeypatch)
    _write(cache / "old.tmp", b"x" * 100, age_hours=48)
    _write(cache / "new.tmp", b"x" * 50, age_hours=1)

    report = cleanup.scan_junk()
    info = report["categories"]["test_cache"]
    assert info["files"] == 1
    assert info["bytes"] == 100
    assert report["total_files"] == 1
    assert report["total_bytes"] == 100


def test_scan_category_filter(tmp_path, monkeypatch):
    """Category filter limits the scan to requested folders."""
    cache = _make_cache(tmp_path, monkeypatch)
    _write(cache / "old.tmp", age_hours=48)

    assert cleanup.scan_junk(categories=["other"])["categories"] == {}
    assert "test_cache" in cleanup.scan_junk(categories=["test_cache"])["categories"]


def test_delete_removes_old_keeps_new(tmp_path, monkeypatch):
    """Deletion removes old junk but never touches recent files."""
    cache = _make_cache(tmp_path, monkeypatch)
    old = _write(cache / "old.tmp", age_hours=48)
    new = _write(cache / "new.tmp", age_hours=1)

    result = cleanup.delete_junk()
    assert result["deleted_files"] == 1
    assert result["freed_bytes"] == 10
    assert not old.exists()
    assert new.exists()


def test_delete_ignores_paths_outside_allowlist(tmp_path, monkeypatch):
    """Only allowlisted folders are ever deleted from."""
    _make_cache(tmp_path, monkeypatch)
    outside = _write(tmp_path / "important.txt", age_hours=48)

    cleanup.delete_junk()
    assert outside.exists()


def test_format_size():
    """Sizes render with sensible units."""
    assert cleanup.format_size(512) == "512 B"
    assert cleanup.format_size(1536) == "1.5 KB"
    assert cleanup.format_size(5 * 1024 ** 3) == "5.0 GB"
