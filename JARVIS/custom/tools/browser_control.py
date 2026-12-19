"""Maya AI browser control tools. LOCAL only.

- open URL / search in default browser
- fetch page content (httpx)
- fill forms, click and take screenshots via Playwright (Node driver)

The Node driver lives in ``browser_driver/`` and uses ``playwright-core`` with
the installed Microsoft Edge / Google Chrome (no browser download needed).
Every browser automation action asks permission first. Form values are never
printed and password values never appear in the permission prompt.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.parse
import webbrowser
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False

_GATE = None
_GATE_LOCK = threading.RLock()

_DRIVER_DIR = Path(__file__).resolve().parent / "browser_driver"
_DRIVER_JS = _DRIVER_DIR / "driver.js"
_PLAYWRIGHT_MODULE = _DRIVER_DIR / "node_modules" / "playwright-core"

PLAYWRIGHT_INSTALL_HINT = (
    "Playwright is not installed. Run: npm install --prefix "
    '"JARVIS/custom/tools/browser_driver" (Maya uses installed Microsoft '
    "Edge / Google Chrome; no browser download needed)."
)


def _find_node() -> str | None:
    found = shutil.which("node")
    if found:
        return found
    candidates = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "nodejs" / "node.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "nodejs" / "node.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def _driver_ready() -> bool:
    return _DRIVER_JS.is_file() and _PLAYWRIGHT_MODULE.is_dir()


HAS_PLAYWRIGHT = _driver_ready()


def set_permission_gate(fn):
    global _GATE
    with _GATE_LOCK:
        _GATE = fn


def _ask_permission(action: str, item: str) -> bool:
    if _GATE is not None:
        try:
            return bool(_GATE(action, item))
        except Exception:
            return False
    try:
        response = input(f"[permission] {action} '{item}'? [y/N]: ").strip().lower()
        return response in ("y", "yes", "true", "1")
    except Exception:
        return False


def open_url(url: str) -> str:
    if not _ask_permission("Open URL", url):
        return "Cancelled"
    try:
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        webbrowser.open(url)
        return f"Opened: {url}"
    except Exception as e:
        return f"Error: {e}"


def search_web(query: str) -> str:
    if not _ask_permission("Web search", query):
        return "Cancelled"
    try:
        url = "https://www.google.com/search?q=" + urllib.parse.quote(query)
        webbrowser.open(url)
        return f"Searching: {query}"
    except Exception as e:
        return f"Error: {e}"


def fetch_page(url: str) -> str:
    """Fetch page content (text). Read-only, no permission needed."""
    if not HAS_HTTPX:
        return "httpx not available"
    try:
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        r = httpx.get(url, timeout=15, follow_redirects=True)
        text = r.text
        # strip tags roughly
        text = re.sub(r"<script.*?</script>", "", text, flags=re.S | re.I)
        text = re.sub(r"<style.*?</style>", "", text, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:3000]
    except Exception as e:
        return f"Fetch error: {e}"


# ---------- Playwright form fill / click / screenshot ----------


def _normalize_url(url: str) -> str:
    value = str(url or "").strip()
    if not value:
        raise ValueError("URL is empty.")
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", value):
        scheme_like = re.match(r"^([a-zA-Z][a-zA-Z0-9+.-]*):(.*)$", value)
        if scheme_like and not re.match(r"^\d", scheme_like.group(2)):
            raise ValueError(
                f"Unsupported URL scheme '{scheme_like.group(1)}': "
                "only http and https are allowed."
            )
        value = "https://" + value
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError(
            f"Unsupported URL scheme '{parsed.scheme}': only http and https are allowed."
        )
    if not parsed.netloc:
        raise ValueError(f"Invalid URL: {url!r}")
    return value


def _normalize_fields(
    fields: Mapping[str, Any] | Sequence[tuple[str, Any]] | None,
) -> list[tuple[str, str]]:
    if not fields:
        return []
    items = fields.items() if isinstance(fields, Mapping) else fields
    result: list[tuple[str, str]] = []
    for item in items:
        try:
            target, value = item
        except (TypeError, ValueError) as exc:
            raise ValueError("Fields must be TARGET=VALUE pairs.") from exc
        target_text = str(target).strip()
        if not target_text:
            raise ValueError("Field target is empty.")
        result.append((target_text, str(value)))
    return result


def _normalize_clicks(clicks: Iterable[str] | str | None) -> list[str]:
    if not clicks:
        return []
    if isinstance(clicks, str):
        clicks = [clicks]
    return [str(item).strip() for item in clicks if str(item).strip()]


def fill_form(
    url: str,
    fields: Mapping[str, Any] | Sequence[tuple[str, Any]] | None = None,
    clicks: Iterable[str] | str | None = None,
    *,
    submit: bool = False,
    screenshot: str | None = None,
    headless: bool = False,
    keep_open: bool = False,
    browser: str = "auto",
    timeout_ms: int = 30000,
    wait_ms: int = 0,
    profile_dir: str | None = None,
) -> dict:
    """Open a URL, fill form fields, optionally click/submit and screenshot.

    ``fields`` is a mapping or sequence of ``(target, value)`` pairs. A target
    can be a visible label, placeholder, field name/id, ARIA label, raw CSS
    selector, or an explicit ``css=`` / ``xpath=`` / ``label=`` / ``name=`` /
    ``id=`` / ``placeholder=`` / ``text=`` / ``role=`` selector.

    Returns a dict: ``{"ok": True, "url", "title", "filled", "clicked",
    "screenshot", "error"}`` on success, or ``{"ok": False, "error": ...}``
    (with ``"cancelled": True`` when permission was denied).
    """
    try:
        normalized_url = _normalize_url(url)
        field_items = _normalize_fields(fields)
        click_items = _normalize_clicks(clicks)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}

    if not HAS_PLAYWRIGHT:
        return {"ok": False, "error": PLAYWRIGHT_INSTALL_HINT}
    if timeout_ms <= 0:
        return {"ok": False, "error": "timeout_ms must be greater than zero."}
    if wait_ms < 0:
        return {"ok": False, "error": "wait_ms cannot be negative."}

    field_names = ", ".join(target for target, _ in field_items) or "none"
    action_desc = f"{normalized_url} fields=[{field_names}]"
    if click_items:
        action_desc += f" clicks=[{', '.join(click_items)}]"
    if submit:
        action_desc += " submit=true"
    if screenshot:
        action_desc += f" screenshot={screenshot}"
    if not _ask_permission("Fill web form", action_desc):
        return {"ok": False, "cancelled": True, "error": "Cancelled"}

    node = _find_node()
    if not node:
        return {
            "ok": False,
            "error": "Node.js was not found. Install Node.js (node.exe on PATH) to run the Playwright browser driver.",
        }

    result: dict[str, Any] = {
        "ok": False,
        "url": normalized_url,
        "title": "",
        "filled": [],
        "clicked": [],
        "screenshot": "",
        "error": "",
    }

    screenshot_path: Path | None = None
    if screenshot:
        try:
            screenshot_path = Path(screenshot).expanduser().resolve()
            screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            result["error"] = f"Invalid screenshot path: {exc}"
            return result

    profile_path: Path | None = None
    if profile_dir:
        try:
            profile_path = Path(profile_dir).expanduser().resolve()
            profile_path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            result["error"] = f"Invalid browser profile path: {exc}"
            return result

    job = {
        "url": normalized_url,
        "fields": [[target, value] for target, value in field_items],
        "clicks": click_items,
        "submit": bool(submit),
        "screenshot": str(screenshot_path) if screenshot_path else None,
        "headless": bool(headless),
        "keep_open": bool(keep_open),
        "browser": browser,
        "timeout_ms": int(timeout_ms),
        "wait_ms": int(wait_ms),
        "profile_dir": str(profile_path) if profile_path else None,
    }

    job_path: str | None = None
    result_path: str | None = None
    proc_timeout: float | None = None
    try:
        fd, job_path = tempfile.mkstemp(prefix="maya_browser_job_", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(job, fh)
        result_path = job_path + ".result.json"
        actions = len(field_items) + len(click_items) + (2 if submit else 0) + 4
        if not (keep_open and not headless):
            proc_timeout = max(30.0, (timeout_ms * actions + wait_ms) / 1000.0 + 15.0)
        proc = subprocess.run(
            [node, str(_DRIVER_JS), job_path, result_path],
            stdin=None if (keep_open and not headless) else subprocess.DEVNULL,
            timeout=proc_timeout,
            check=False,
        )
        payload: Any = None
        if result_path and Path(result_path).is_file():
            try:
                payload = json.loads(Path(result_path).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                payload = None
        if not isinstance(payload, dict):
            result["error"] = f"Browser driver failed (exit code {proc.returncode})."
            return result
        result["ok"] = bool(payload.get("ok"))
        result["url"] = str(payload.get("url") or normalized_url)
        result["title"] = str(payload.get("title") or "")
        filled = payload.get("filled")
        clicked = payload.get("clicked")
        result["filled"] = filled if isinstance(filled, list) else []
        result["clicked"] = clicked if isinstance(clicked, list) else []
        result["screenshot"] = str(payload.get("screenshot") or "")
        result["error"] = str(payload.get("error") or "")
        return result
    except subprocess.TimeoutExpired:
        if proc_timeout is not None:
            result["error"] = f"Browser action timed out after {proc_timeout:.0f}s."
        else:
            result["error"] = "Browser action timed out."
        return result
    except (OSError, ValueError) as exc:
        result["error"] = str(exc).strip() or exc.__class__.__name__
        return result
    finally:
        for path in (job_path, result_path):
            if path:
                try:
                    Path(path).unlink(missing_ok=True)
                except OSError:
                    pass


def _result_text(result: dict) -> str:
    if not result.get("ok"):
        return str(result.get("error") or "Failed")
    parts = [f"Opened: {result['url']}"]
    filled = result.get("filled") or []
    if filled:
        parts.append(f"filled {len(filled)} field(s)")
    clicked = result.get("clicked") or []
    if clicked:
        parts.append("clicked " + ", ".join(clicked))
    if result.get("screenshot"):
        parts.append(f"screenshot: {result['screenshot']}")
    return "; ".join(parts)


def browser_click(selector: str, url: str, *, headless: bool = False) -> str:
    """Open URL and click one target (label, text, CSS or Playwright selector)."""
    return _result_text(fill_form(url, clicks=[selector], headless=headless))


def browser_fill(
    selector: str,
    text: str,
    url: str,
    *,
    headless: bool = False,
) -> str:
    """Open URL and fill one field (label, placeholder, name/id or selector)."""
    return _result_text(fill_form(url, fields=[(selector, text)], headless=headless))


def browser_screenshot(url: str, path: str | None = None, *, headless: bool = False) -> str:
    """Open URL and save a full-page screenshot."""
    target = path
    if not target:
        fd, target = tempfile.mkstemp(prefix="maya_browser_", suffix=".png")
        os.close(fd)
    result = fill_form(url, screenshot=target, headless=headless)
    if result.get("ok"):
        return f"Screenshot saved: {result['screenshot']}"
    return _result_text(result)


__all__ = [
    "PLAYWRIGHT_INSTALL_HINT",
    "open_url",
    "search_web",
    "fetch_page",
    "fill_form",
    "browser_click",
    "browser_fill",
    "browser_screenshot",
    "set_permission_gate",
    "HAS_PLAYWRIGHT",
    "HAS_HTTPX",
]
