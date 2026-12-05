"""``maya doctor`` self-check tests."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import doctor


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("MAYA_SECURITY_STORE", str(tmp_path / "security.json"))
    monkeypatch.setenv("MAYA_AUDIT_LOG", str(tmp_path / "audit.log"))
    monkeypatch.setenv("MAYA_LOG_FILE", str(tmp_path / "maya.jsonl"))


def _healthy() -> dict:
    return {
        "status": "ok",
        "all_models_loaded": [
            {"model_name": "Qwen3.5-2B-GGUF", "device": "gpu", "recipe": "llamacpp"}
        ],
    }


def test_checks_have_names_and_statuses() -> None:
    checks = doctor.run_checks(health=_healthy(), check_network=False)
    names = {check["name"] for check in checks}
    assert {"config", "engine", "security", "TTS voices", "STT models"} <= names
    assert all(check["status"] in {"ok", "warn", "fail"} for check in checks)


def test_engine_ok_when_health_is_good() -> None:
    checks = {check["name"]: check for check in doctor.run_checks(health=_healthy())}
    assert checks["engine"]["status"] == "ok"
    assert "Qwen3.5-2B-GGUF" in checks["engine"]["detail"]


def test_engine_warns_when_unreachable() -> None:
    checks = {check["name"]: check for check in doctor.run_checks(check_network=False)}
    assert checks["engine"]["status"] == "warn"


def test_summary_counts() -> None:
    checks = [
        {"name": "a", "status": "ok", "detail": ""},
        {"name": "b", "status": "warn", "detail": ""},
        {"name": "c", "status": "fail", "detail": ""},
        {"name": "d", "status": "fail", "detail": ""},
    ]
    assert doctor.summary(checks) == {"ok": 1, "warn": 1, "fail": 2}


def test_cli_doctor_json_output() -> None:
    result = CliRunner().invoke(cli.main, ["doctor", "--json", "--no-network"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert isinstance(payload, list)
    assert any(item["name"] == "config" for item in payload)


def test_cli_doctor_exits_nonzero_on_failure(monkeypatch) -> None:
    monkeypatch.setattr(
        doctor,
        "run_checks",
        lambda **kwargs: [{"name": "config", "status": "fail", "detail": "missing"}],
    )
    result = CliRunner().invoke(cli.main, ["doctor", "--no-network"])
    assert result.exit_code != 0
