"""Read-only disk space analyzer: large files and top-level folder totals.

Nothing here deletes, moves or modifies files. Symlinks, Windows reparse
points and unreadable paths are skipped safely. Default root is the user's
Downloads folder; pass an explicit path to scan somewhere else.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Any

from .cleanup import format_size

DEFAULT_MIN_MB = 100.0
DEFAULT_TOP = 20

_REPARSE_FLAG = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def default_root() -> Path:
    """Default folder to inspect."""
    return Path.home() / "Downloads"


def _resolve_root(root: str | os.PathLike[str] | None) -> Path:
    path = Path(root).expanduser() if root else default_root()
    if not path.exists():
        raise ValueError(f"folder not found: {path}")
    if not path.is_dir():
        raise ValueError(f"not a folder: {path}")
    return path


def _should_skip(entry: os.DirEntry[str]) -> bool:
    """True for symlinks, reparse points or entries that cannot be stat'ed."""
    try:
        if entry.is_symlink():
            return True
        info = entry.stat(follow_symlinks=False)
    except OSError:
        return True
    attrs = getattr(info, "st_file_attributes", 0)
    return bool(attrs & _REPARSE_FLAG)


def _parse_top(top: int) -> int:
    try:
        value = int(top)
    except (TypeError, ValueError) as exc:
        raise ValueError("top must be a whole number") from exc
    if value < 1:
        raise ValueError("top must be at least 1")
    return value


def scan_large_files(
    root: str | os.PathLike[str] | None = None,
    min_mb: float = DEFAULT_MIN_MB,
    top: int = DEFAULT_TOP,
) -> dict[str, Any]:
    """Return the largest files at or above ``min_mb`` (read-only)."""
    base = _resolve_root(root)
    try:
        min_value = float(min_mb)
    except (TypeError, ValueError) as exc:
        raise ValueError("min_mb must be a number") from exc
    if min_value < 0:
        raise ValueError("min_mb must be 0 or more")
    top_n = _parse_top(top)
    threshold = min_value * 1024 * 1024

    matches: list[tuple[int, str]] = []
    scanned = 0
    errors = 0
    stack: list[Path] = [base]
    while stack:
        current = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            errors += 1
            continue
        for entry in entries:
            try:
                if _should_skip(entry):
                    continue
                info = entry.stat(follow_symlinks=False)
                if entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                    continue
                if not entry.is_file(follow_symlinks=False):
                    continue
                scanned += 1
                size = int(info.st_size)
                if size >= threshold:
                    matches.append((size, str(Path(entry.path))))
            except OSError:
                errors += 1
                continue

    matches.sort(key=lambda pair: (-pair[0], pair[1].lower()))
    matched_bytes = sum(size for size, _ in matches)
    shown = [
        {"path": path, "size_bytes": size, "size": format_size(size)}
        for size, path in matches[:top_n]
    ]
    return {
        "root": str(base),
        "min_mb": min_value,
        "scanned_files": scanned,
        "match_count": len(matches),
        "matched_bytes": matched_bytes,
        "shown": len(shown),
        "matches": shown,
        "errors": errors,
    }


def scan_folder_totals(
    root: str | os.PathLike[str] | None = None, top: int = DEFAULT_TOP
) -> dict[str, Any]:
    """Return top-level folder sizes under ``root`` (read-only)."""
    base = _resolve_root(root)
    top_n = _parse_top(top)
    try:
        entries = list(os.scandir(base))
    except OSError as exc:
        raise OSError(f"could not read folder: {base}") from exc

    errors = 0
    loose_files = 0
    loose_bytes = 0
    directories: list[tuple[str, Path]] = []
    for entry in entries:
        try:
            if _should_skip(entry):
                continue
            info = entry.stat(follow_symlinks=False)
            if entry.is_dir(follow_symlinks=False):
                directories.append((entry.name, Path(entry.path)))
            elif entry.is_file(follow_symlinks=False):
                loose_files += 1
                loose_bytes += int(info.st_size)
        except OSError:
            errors += 1
            continue

    stats: list[dict[str, Any]] = []
    total_files = loose_files
    total_bytes = loose_bytes
    for name, path in directories:
        size = 0
        files = 0
        stack: list[Path] = [path]
        while stack:
            current = stack.pop()
            try:
                children = list(os.scandir(current))
            except OSError:
                errors += 1
                continue
            for entry in children:
                try:
                    if _should_skip(entry):
                        continue
                    info = entry.stat(follow_symlinks=False)
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(Path(entry.path))
                    elif entry.is_file(follow_symlinks=False):
                        files += 1
                        size += int(info.st_size)
                except OSError:
                    errors += 1
                    continue
        stats.append(
            {
                "name": name,
                "path": str(path),
                "size_bytes": size,
                "size": format_size(size),
                "files": files,
            }
        )
        total_files += files
        total_bytes += size

    stats.sort(key=lambda item: (-item["size_bytes"], item["name"].lower()))
    return {
        "root": str(base),
        "folder_count": len(stats),
        "folders": stats[:top_n],
        "loose_files": loose_files,
        "loose_bytes": loose_bytes,
        "loose_size": format_size(loose_bytes),
        "total_files": total_files,
        "total_bytes": total_bytes,
        "total_size": format_size(total_bytes),
        "errors": errors,
    }


__all__ = [
    "DEFAULT_MIN_MB",
    "DEFAULT_TOP",
    "default_root",
    "scan_large_files",
    "scan_folder_totals",
]
