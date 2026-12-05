"""Shared pytest fixtures for the Maya AI test suite.

The translation module keeps a module-level LRU cache. Tests inject different
fake engines for the same input text, so the cache must be reset between tests
to keep them independent. Production behaviour is unaffected.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _reset_translation_cache() -> None:
    """Clear the translation LRU cache before every test."""
    from custom.tools.language import clear_translation_cache

    clear_translation_cache()


@pytest.fixture(autouse=True)
def _isolate_new_stores(tmp_path, monkeypatch) -> None:
    """Keep audit/log/expense writes out of the real offline memory.

    ``maya`` commands record audit and structured-log events, so any CLI test
    would otherwise append fake entries to the user's real files. Individual
    tests can still point these variables somewhere else.
    """
    monkeypatch.setenv("MAYA_AUDIT_LOG", str(tmp_path / "audit.log"))
    monkeypatch.setenv("MAYA_LOG_FILE", str(tmp_path / "maya.jsonl"))
    monkeypatch.setenv("MAYA_EXPENSE_STORE", str(tmp_path / "expenses.json"))
