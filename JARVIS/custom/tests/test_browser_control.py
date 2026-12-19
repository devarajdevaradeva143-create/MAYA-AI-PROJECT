"""Browser control tests: Playwright form fill (unit + optional real browser)."""

from __future__ import annotations

import http.server
import json
import threading

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import browser_control


def test_normalize_url_adds_https() -> None:
    assert browser_control._normalize_url("example.com/form") == "https://example.com/form"
    assert browser_control._normalize_url("http://example.com") == "http://example.com"


@pytest.mark.parametrize("url", ["", "   ", "ftp://example.com", "javascript:alert(1)", "https://"])
def test_normalize_url_rejects_bad_urls(url: str) -> None:
    with pytest.raises(ValueError):
        browser_control._normalize_url(url)


def test_fill_form_requires_playwright(monkeypatch) -> None:
    monkeypatch.setattr(browser_control, "HAS_PLAYWRIGHT", False)
    result = browser_control.fill_form("example.com", fields=[("Name", "Deva")])
    assert result["ok"] is False
    assert "Playwright is not installed" in result["error"]


def test_fill_form_rejects_bad_field_spec(monkeypatch) -> None:
    monkeypatch.setattr(browser_control, "HAS_PLAYWRIGHT", True)
    result = browser_control.fill_form("example.com", fields=["not-a-pair"])
    assert result["ok"] is False
    assert "TARGET=VALUE" in result["error"]


def test_fill_form_permission_denied(monkeypatch) -> None:
    monkeypatch.setattr(browser_control, "HAS_PLAYWRIGHT", True)
    captured = {}

    def deny(action: str, item: str) -> bool:
        captured.update(action=action, item=item)
        return False

    monkeypatch.setattr(browser_control, "_ask_permission", deny)
    result = browser_control.fill_form(
        "example.com/form",
        fields=[("Name", "Deva"), ("Password", "super-secret")],
        clicks=["Submit"],
    )
    assert result == {"ok": False, "cancelled": True, "error": "Cancelled"}
    assert captured["action"] == "Fill web form"
    assert "Name" in captured["item"]
    assert "Password" in captured["item"]
    assert "Deva" not in captured["item"]
    assert "super-secret" not in captured["item"]


def test_fill_form_rejects_negative_wait(monkeypatch) -> None:
    monkeypatch.setattr(browser_control, "HAS_PLAYWRIGHT", True)
    result = browser_control.fill_form("example.com", wait_ms=-1)
    assert result["ok"] is False
    assert "wait_ms" in result["error"]


def test_browser_fill_wrapper_uses_fill_form(monkeypatch) -> None:
    captured = {}

    def fake_fill_form(url, **kwargs):
        captured.update(url=url, **kwargs)
        return {
            "ok": True,
            "url": "https://example.com",
            "filled": [{"target": "Email", "status": "filled"}],
            "clicked": [],
            "screenshot": "",
        }

    monkeypatch.setattr(browser_control, "fill_form", fake_fill_form)
    text = browser_control.browser_fill("Email", "a@b.com", "example.com")
    assert captured["fields"] == [("Email", "a@b.com")]
    assert "filled 1 field" in text


def test_cli_web_fill_passes_options(monkeypatch) -> None:
    captured = {}

    def fake_fill_form(url, **kwargs):
        captured.update(url=url, **kwargs)
        return {
            "ok": True,
            "url": "https://example.com/form",
            "title": "Form",
            "filled": [{"target": "Name", "status": "filled"}],
            "clicked": ["Submit"],
            "screenshot": "C:\\tmp\\shot.png",
            "error": "",
        }

    monkeypatch.setattr(browser_control, "fill_form", fake_fill_form)
    result = CliRunner().invoke(
        cli.main,
        [
            "web",
            "fill",
            "example.com/form",
            "--field",
            "Name=Deva",
            "--field",
            "Email=deva@example.com",
            "--click",
            "Submit",
            "--screenshot",
            "C:\\tmp\\shot.png",
            "--headless",
            "--wait-ms",
            "250",
        ],
    )
    assert result.exit_code == 0, result.output
    assert captured["url"] == "example.com/form"
    assert captured["fields"] == [("Name", "Deva"), ("Email", "deva@example.com")]
    assert captured["clicks"] == ["Submit"]
    assert captured["headless"] is True
    assert captured["wait_ms"] == 250
    assert captured["screenshot"] == "C:\\tmp\\shot.png"
    assert "Opened: https://example.com/form" in result.output
    assert "Filled: Name (filled)" in result.output
    assert "Clicked: Submit" in result.output
    assert "Screenshot: C:\\tmp\\shot.png" in result.output


def test_cli_web_fill_value_can_contain_equals(monkeypatch) -> None:
    captured = {}

    def fake_fill_form(url, **kwargs):
        captured.update(fields=kwargs["fields"])
        return {
            "ok": True,
            "url": "https://example.com",
            "filled": [],
            "clicked": [],
            "screenshot": "",
        }

    monkeypatch.setattr(browser_control, "fill_form", fake_fill_form)
    result = CliRunner().invoke(
        cli.main, ["web", "fill", "example.com", "--field", "Code=a=b=c"]
    )
    assert result.exit_code == 0, result.output
    assert captured["fields"] == [("Code", "a=b=c")]


def test_cli_web_fill_fields_json_supports_selectors_with_equals(monkeypatch) -> None:
    captured = {}

    def fake_fill_form(url, **kwargs):
        captured.update(fields=kwargs["fields"])
        return {
            "ok": True,
            "url": "https://example.com",
            "filled": [],
            "clicked": [],
            "screenshot": "",
        }

    monkeypatch.setattr(browser_control, "fill_form", fake_fill_form)
    payload = json.dumps({"css=input[name=\"email\"]": "a@b.com"})
    result = CliRunner().invoke(
        cli.main, ["web", "fill", "example.com", "--fields-json", payload]
    )
    assert result.exit_code == 0, result.output
    assert captured["fields"] == [('css=input[name="email"]', "a@b.com")]


def test_cli_web_fill_fields_json_invalid() -> None:
    result = CliRunner().invoke(
        cli.main, ["web", "fill", "example.com", "--fields-json", "[1, 2, 3]"]
    )
    assert result.exit_code != 0
    assert "fields-json" in result.output

    result = CliRunner().invoke(
        cli.main, ["web", "fill", "example.com", "--fields-json", "{not json"]
    )
    assert result.exit_code != 0
    assert "not valid JSON" in result.output


def test_cli_web_fill_rejects_bad_field() -> None:
    result = CliRunner().invoke(cli.main, ["web", "fill", "example.com", "--field", "NoEquals"])
    assert result.exit_code != 0
    assert "TARGET=VALUE" in result.output


def test_cli_web_fill_cancelled(monkeypatch) -> None:
    monkeypatch.setattr(
        browser_control,
        "fill_form",
        lambda *args, **kwargs: {"ok": False, "cancelled": True, "error": "Cancelled"},
    )
    result = CliRunner().invoke(cli.main, ["web", "fill", "example.com"])
    assert result.exit_code == 0, result.output
    assert "Cancelled" in result.output


def test_cli_web_fill_error(monkeypatch) -> None:
    monkeypatch.setattr(
        browser_control,
        "fill_form",
        lambda *args, **kwargs: {"ok": False, "error": "Field not found: 'Email'"},
    )
    result = CliRunner().invoke(cli.main, ["web", "fill", "example.com"])
    assert result.exit_code != 0
    assert "Field not found" in result.output


class _FormHandler(http.server.BaseHTTPRequestHandler):
    page = """<!doctype html>
<html><body>
<form id="form" onsubmit="event.preventDefault();
  document.title = document.getElementById('name').value + '|' +
    document.getElementById('email').value + '|' +
    document.getElementById('country').value + '|' +
    (document.getElementById('agree').checked ? 'yes' : 'no');">
  <label for="name">Name</label>
  <input id="name" name="name" required>
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <label for="country">Country</label>
  <select id="country" name="country">
    <option value="">Choose</option>
    <option value="IN">India</option>
    <option value="US">USA</option>
  </select>
  <label><input id="agree" name="agree" type="checkbox"> Agree</label>
  <button type="submit">Submit</button>
</form>
</body></html>"""

    def do_GET(self) -> None:  # noqa: N802 - http.server API
        body = self.page.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass


@pytest.mark.skipif(not browser_control.HAS_PLAYWRIGHT, reason="Playwright not installed")
def test_real_playwright_fills_and_submits_local_form(tmp_path, monkeypatch) -> None:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _FormHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(browser_control, "_ask_permission", lambda action, item: True)
    shot = tmp_path / "filled.png"
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    try:
        result = browser_control.fill_form(
            url,
            fields=[
                ("Name", "Deva"),
                ("Email", "deva@example.com"),
                ("Country", "India"),
                ("Agree", "yes"),
            ],
            submit=True,
            screenshot=str(shot),
            headless=True,
            timeout_ms=15000,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    if not result.get("ok") and "Could not start Edge" in str(result.get("error")):
        pytest.skip(f"No Playwright browser available: {result['error']}")

    assert result["ok"], result.get("error")
    assert result["title"] == "Deva|deva@example.com|IN|yes"
    assert [item["status"] for item in result["filled"]] == [
        "filled",
        "filled",
        "selected",
        "checked",
    ]
    assert result["clicked"] == ["submit"]
    assert shot.is_file() and shot.stat().st_size > 1000
