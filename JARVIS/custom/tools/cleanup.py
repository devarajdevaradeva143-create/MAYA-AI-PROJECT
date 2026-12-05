"""Maya AI PC cleanup tools. LOCAL only.

Scans well-known junk locations (user temp, Windows temp, browser caches,
internet cache) and reports reclaimable space. Deletion is opt-in, limited
to the scanned allowlist and to files older than a minimum age, and the CLI
always lists what will be deleted before asking for confirmation.
"""

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, Optional

DEFAULT_MIN_AGE_HOURS = 24.0


def junk_locations() -> Dict[str, Path]:
    """Return the allowlist of junk directories (category -> path).

    Only folders listed here can ever be scanned or deleted; user-supplied
    paths are not accepted.
    """
    locations: Dict[str, Path] = {"user_temp": Path(tempfile.gettempdir())}
    windir = os.environ.get("WINDIR", r"C:\Windows")
    locations["windows_temp"] = Path(windir) / "Temp"
    local = os.environ.get("LOCALAPPDATA")
    if local:
        base = Path(local)
        locations["chrome_cache"] = base / "Google" / "Chrome" / "User Data" / "Default" / "Cache"
        locations["edge_cache"] = base / "Microsoft" / "Edge" / "User Data" / "Default" / "Cache"
        locations["inet_cache"] = base / "Microsoft" / "Windows" / "INetCache"
    return locations


def format_size(num_bytes: float) -> str:
    """Human readable size: 1234567 -> '1.2 MB'."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def _iter_old_files(root: Path, min_age_hours: float) -> Iterator[os.DirEntry]:
    """Yield files under ``root`` older than ``min_age_hours``.

    Follows no symlinks, skips unreadable folders and disappears safely if
    the tree changes while walking.
    """
    cutoff = time.time() - min_age_hours * 3600
    stack = [root]
    while stack:
        current = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            continue
        for entry in entries:
            try:
                if entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                elif (
                    entry.is_file(follow_symlinks=False)
                    and entry.stat(follow_symlinks=False).st_mtime < cutoff
                ):
                    yield entry
            except OSError:
                continue


def scan_junk(
    categories: Optional[Iterable[str]] = None,
    min_age_hours: float = DEFAULT_MIN_AGE_HOURS,
) -> Dict[str, Any]:
    """Scan allowlisted junk folders; return file counts and bytes per category."""
    wanted = set(categories) if categories else None
    report: Dict[str, Any] = {
        "categories": {},
        "total_files": 0,
        "total_bytes": 0,
        "min_age_hours": min_age_hours,
    }
    for name, root in junk_locations().items():
        if wanted is not None and name not in wanted:
            continue
        info: Dict[str, Any] = {
            "path": str(root),
            "exists": root.is_dir(),
            "files": 0,
            "bytes": 0,
        }
        if root.is_dir():
            for entry in _iter_old_files(root, min_age_hours):
                try:
                    info["files"] += 1
                    info["bytes"] += entry.stat(follow_symlinks=False).st_size
                except OSError:
                    continue
        report["categories"][name] = info
        report["total_files"] += info["files"]
        report["total_bytes"] += info["bytes"]
    return report


def delete_junk(
    categories: Optional[Iterable[str]] = None,
    min_age_hours: float = DEFAULT_MIN_AGE_HOURS,
) -> Dict[str, Any]:
    """Delete old junk files inside the allowlist only.

    Returns deleted/freed counters plus per-category errors. Locked files
    (e.g. in use by a browser) are counted as errors and left untouched.
    """
    wanted = set(categories) if categories else None
    result: Dict[str, Any] = {
        "deleted_files": 0,
        "freed_bytes": 0,
        "errors": 0,
        "categories": {},
    }
    for name, root in junk_locations().items():
        if wanted is not None and name not in wanted:
            continue
        info: Dict[str, int] = {"deleted": 0, "freed": 0, "errors": 0}
        if root.is_dir():
            for entry in _iter_old_files(root, min_age_hours):
                try:
                    size = entry.stat(follow_symlinks=False).st_size
                    os.unlink(entry.path)
                    info["deleted"] += 1
                    info["freed"] += size
                except OSError:
                    info["errors"] += 1
        result["categories"][name] = info
        result["deleted_files"] += info["deleted"]
        result["freed_bytes"] += info["freed"]
        result["errors"] += info["errors"]
    return result


__all__ = [
    "DEFAULT_MIN_AGE_HOURS",
    "junk_locations",
    "format_size",
    "scan_junk",
    "delete_junk",
]
