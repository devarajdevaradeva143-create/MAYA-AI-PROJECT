"""Smart file organizer - dry-run first, never deletes or overwrites.

Only top-level files in the chosen folder are moved into category folders.
Hidden/system files, symlinks, Windows reparse points and in-progress
downloads are skipped. Every successful apply writes a local undo log to
``MAYA AI/memory/offline/organizer_runs.json`` (override with
``MAYA_ORGANIZER_STORE``).
"""

from __future__ import annotations

import os
import stat
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from .local_store import load_json, resolve_store, save_json

ENV_ORGANIZER_STORE = "MAYA_ORGANIZER_STORE"
STORE_FILENAME = "organizer_runs.json"
MAX_RUNS = 20

CATEGORY_ORDER = [
    "Images",
    "Documents",
    "Videos",
    "Audio",
    "Archives",
    "Installers",
    "Code",
    "Other",
]

_EXTENSIONS: dict[str, set[str]] = {
    "Images": {
        ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff",
        ".svg", ".heic", ".ico", ".raw",
    },
    "Documents": {
        ".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".xls", ".xlsx",
        ".ppt", ".pptx", ".csv", ".md", ".epub", ".mobi", ".log",
    },
    "Videos": {
        ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v",
        ".3gp", ".mpeg", ".mpg",
    },
    "Audio": {
        ".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma", ".opus",
        ".aiff",
    },
    "Archives": {
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso", ".cab",
    },
    "Installers": {
        ".exe", ".msi", ".msix", ".appx", ".dmg", ".pkg", ".deb", ".rpm",
    },
    "Code": {
        ".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".htm", ".css",
        ".scss", ".json", ".xml", ".yaml", ".yml", ".toml", ".c", ".h",
        ".cpp", ".hpp", ".cs", ".java", ".go", ".rs", ".php", ".rb", ".sh",
        ".ps1", ".bat", ".cmd", ".sql", ".ipynb",
    },
}

EXTENSION_MAP: dict[str, str] = {
    extension: category
    for category, extensions in _EXTENSIONS.items()
    for extension in extensions
}

IN_PROGRESS_SUFFIXES = {".crdownload", ".part", ".partial", ".download", ".tmp"}

_HIDDEN_FLAG = getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0x2)
_SYSTEM_FLAG = getattr(stat, "FILE_ATTRIBUTE_SYSTEM", 0x4)
_REPARSE_FLAG = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def store_path() -> Path:
    """Active organizer run log (env override wins)."""
    return resolve_store(ENV_ORGANIZER_STORE, STORE_FILENAME)


def category_for_filename(name: str) -> str:
    """Map a filename extension to one of ``CATEGORY_ORDER``."""
    suffix = Path(str(name)).suffix.lower()
    return EXTENSION_MAP.get(suffix, "Other")


def _resolve_folder(folder: str | os.PathLike[str]) -> Path:
    path = Path(folder).expanduser()
    if not path.exists():
        raise ValueError(f"folder not found: {path}")
    if not path.is_dir():
        raise ValueError(f"not a folder: {path}")
    return path


def _skip_reason(
    name: str, info: Any, is_symlink: bool = False
) -> str | None:
    """Why a top-level file must be left alone, or ``None`` to organize it."""
    if is_symlink:
        return "symlink"
    if name.startswith("."):
        return "hidden"
    attrs = getattr(info, "st_file_attributes", 0)
    if attrs & _REPARSE_FLAG:
        return "reparse"
    if attrs & (_HIDDEN_FLAG | _SYSTEM_FLAG):
        return "hidden"
    if Path(name).suffix.lower() in IN_PROGRESS_SUFFIXES:
        return "in-progress"
    return None


def _safe_destination(
    folder: Path, category: str, name: str, reserved: set[str]
) -> Path:
    """Conflict-safe destination that never overwrites an existing file."""
    destination = folder / category
    candidate = destination / name
    stem, suffix = candidate.stem, candidate.suffix
    counter = 1
    while candidate.exists() or str(candidate).lower() in reserved:
        candidate = destination / f"{stem} ({counter}){suffix}"
        counter += 1
    reserved.add(str(candidate).lower())
    return candidate


def build_organize_plan(folder: str | os.PathLike[str]) -> dict[str, Any]:
    """Describe what would move where; changes nothing on disk."""
    base = _resolve_folder(folder)
    try:
        entries = list(os.scandir(base))
    except OSError as exc:
        raise OSError(f"could not read folder: {base}") from exc

    moves: list[dict[str, Any]] = []
    skipped: dict[str, int] = {}
    counts: dict[str, int] = {}
    reserved: set[str] = set()
    for entry in entries:
        try:
            if entry.is_symlink():
                skipped["symlink"] = skipped.get("symlink", 0) + 1
                continue
            info = entry.stat(follow_symlinks=False)
            if entry.is_dir(follow_symlinks=False):
                continue
            if not entry.is_file(follow_symlinks=False):
                skipped["other"] = skipped.get("other", 0) + 1
                continue
            reason = _skip_reason(entry.name, info)
            if reason:
                skipped[reason] = skipped.get(reason, 0) + 1
                continue
            category = category_for_filename(entry.name)
            destination = _safe_destination(base, category, entry.name, reserved)
            moves.append(
                {
                    "src": str(Path(entry.path)),
                    "dest": str(destination),
                    "name": entry.name,
                    "category": category,
                    "size_bytes": int(info.st_size),
                }
            )
            counts[category] = counts.get(category, 0) + 1
        except OSError:
            skipped["unreadable"] = skipped.get("unreadable", 0) + 1
            continue

    moves.sort(
        key=lambda item: (CATEGORY_ORDER.index(item["category"]), item["name"].lower())
    )
    return {
        "folder": str(base),
        "moves": moves,
        "counts": {category: counts[category] for category in CATEGORY_ORDER if category in counts},
        "total_files": len(moves),
        "total_bytes": sum(item["size_bytes"] for item in moves),
        "skipped": dict(sorted(skipped.items())),
    }


def _load_runs() -> list[dict[str, Any]]:
    data = load_json(store_path(), {})
    raw = data.get("runs") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    runs = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        moved = item.get("moved")
        if not isinstance(moved, list):
            continue
        runs.append(
            {
                "id": str(item.get("id") or uuid4().hex[:10]),
                "folder": str(item.get("folder") or ""),
                "applied_at": str(item.get("applied_at") or ""),
                "moved": [
                    {
                        "src": str(row.get("src", "")),
                        "dest": str(row.get("dest", "")),
                    }
                    for row in moved
                    if isinstance(row, dict)
                ],
            }
        )
    return runs


def last_organize_run() -> dict[str, Any] | None:
    """Most recent recorded run, if any."""
    runs = _load_runs()
    return runs[-1] if runs else None


def apply_organize_plan(folder: str | os.PathLike[str]) -> dict[str, Any]:
    """Move files into category folders; never overwrites, records undo log."""
    plan = build_organize_plan(folder)
    base = Path(plan["folder"])
    moved: list[dict[str, Any]] = []
    failed: list[dict[str, str]] = []
    reserved: set[str] = set()
    for item in plan["moves"]:
        source = Path(item["src"])
        destination = _safe_destination(base, item["category"], item["name"], reserved)
        try:
            if not source.is_file():
                raise FileNotFoundError(f"source disappeared: {source}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.rename(source, destination)
            moved.append(
                {
                    "src": str(source),
                    "dest": str(destination),
                    "name": item["name"],
                    "category": item["category"],
                    "size_bytes": item["size_bytes"],
                }
            )
        except OSError as exc:
            failed.append({"src": str(source), "error": str(exc)})

    run_id = None
    undo_saved = True
    applied_at = datetime.now().isoformat(timespec="seconds")
    if moved:
        run_id = f"org_{uuid4().hex[:10]}"
        runs = _load_runs()
        runs.append(
            {
                "id": run_id,
                "folder": str(base),
                "applied_at": applied_at,
                "moved": [{"src": item["src"], "dest": item["dest"]} for item in moved],
            }
        )
        undo_saved = save_json(store_path(), {"runs": runs[-MAX_RUNS:]})
    return {
        "folder": str(base),
        "run_id": run_id,
        "applied_at": applied_at,
        "moved": moved,
        "count": len(moved),
        "failed": failed,
        "total_bytes": sum(item["size_bytes"] for item in moved),
        "undo_saved": undo_saved,
    }


def undo_last_organize() -> dict[str, Any]:
    """Reverse the most recent run where safe; report conflicts."""
    runs = _load_runs()
    if not runs:
        return {"ok": False, "error": "No organize run to undo."}
    run = runs[-1]
    base = Path(run.get("folder") or "")
    if not base.is_dir():
        return {
            "ok": False,
            "error": f"organized folder no longer exists: {base}",
        }
    restored: list[dict[str, str]] = []
    skipped: list[dict[str, str]] = []
    remaining: list[dict[str, str]] = []
    for item in reversed(run["moved"]):
        source = Path(item["src"])
        destination = Path(item["dest"])
        if not destination.is_file():
            skipped.append(
                {"src": str(source), "dest": str(destination), "reason": "organized file is missing"}
            )
            remaining.append(item)
            continue
        if source.exists():
            skipped.append(
                {"src": str(source), "dest": str(destination), "reason": "original path already exists"}
            )
            remaining.append(item)
            continue
        try:
            source.parent.mkdir(parents=True, exist_ok=True)
            os.rename(destination, source)
            restored.append({"src": str(source), "dest": str(destination)})
        except OSError as exc:
            skipped.append(
                {"src": str(source), "dest": str(destination), "reason": str(exc)}
            )
            remaining.append(item)

    if remaining:
        run["moved"] = remaining
        runs[-1] = run
    else:
        runs.pop()
    undo_saved = save_json(store_path(), {"runs": runs})
    return {
        "ok": True,
        "run_id": run.get("id"),
        "folder": str(base),
        "restored": restored,
        "count": len(restored),
        "skipped": skipped,
        "skipped_count": len(skipped),
        "remaining": len(remaining),
        "undo_saved": undo_saved,
    }


__all__ = [
    "ENV_ORGANIZER_STORE",
    "CATEGORY_ORDER",
    "EXTENSION_MAP",
    "IN_PROGRESS_SUFFIXES",
    "store_path",
    "category_for_filename",
    "build_organize_plan",
    "apply_organize_plan",
    "last_organize_run",
    "undo_last_organize",
]
