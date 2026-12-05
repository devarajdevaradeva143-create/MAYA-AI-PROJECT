"""Tests for server token auth and rate limiting.

Security contract section 16: hashed tokens only on disk, revoked/expired
tokens fail, auth failures are rate limited per client IP.
"""

import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from custom.server.auth import (
    RateLimiter,
    TokenStore,
    authenticate,
    hash_token,
    new_token,
)
from custom.server.errors import ApiError


def _store(tmp_path) -> TokenStore:
    return TokenStore(tmp_path / "tokens.json")


def _add_device(store: TokenStore, token: str, expires_in: float = 3600) -> None:
    store.add(
        device_id="dev1",
        name="phone",
        token_hash=hash_token(token),
        expires_at=int(time.time() + expires_in),
    )


# ── RateLimiter ───────────────────────────────────────────────────────────

def test_ratelimiter_blocks_after_limit():
    """The (limit+1)-th hit raises 1005 / HTTP 429."""
    limiter = RateLimiter()
    for _ in range(3):
        limiter.hit("k", 3, 60)
    with pytest.raises(ApiError) as exc:
        limiter.hit("k", 3, 60)
    assert exc.value.code == 1005
    assert exc.value.status == 429


def test_ratelimiter_window_slides():
    """Old hits leave the window, so the key works again later."""
    clock = [0.0]
    limiter = RateLimiter(clock=lambda: clock[0])
    for _ in range(3):
        limiter.hit("k", 3, 60)
    clock[0] = 61.0
    limiter.hit("k", 3, 60)  # no raise: previous hits expired


def test_ratelimiter_separate_keys():
    """One key being limited does not block another key."""
    limiter = RateLimiter()
    for _ in range(2):
        limiter.hit("a", 2, 60)
    limiter.hit("b", 2, 60)


# ── TokenStore ───────────────────────────────────────────────────────────

def test_token_store_roundtrip_and_no_plaintext(tmp_path):
    """A token resolves to its device, and only the hash is on disk."""
    store = _store(tmp_path)
    token = new_token()
    _add_device(store, token)

    record = store.find_by_hash(hash_token(token))
    assert record is not None
    assert record.device_id == "dev1"

    raw_file = (tmp_path / "tokens.json").read_text(encoding="utf-8")
    assert token not in raw_file
    assert hash_token(token) in raw_file


def test_update_token_rotates(tmp_path):
    """Rotation invalidates the old token immediately."""
    store = _store(tmp_path)
    old = new_token()
    _add_device(store, old)

    fresh = new_token()
    store.update_token("dev1", hash_token(fresh), int(time.time()) + 7200)

    assert store.find_by_hash(hash_token(old)) is None
    assert store.find_by_hash(hash_token(fresh)) is not None


# ── authenticate ─────────────────────────────────────────────────────────

def test_authenticate_accepts_valid_token(tmp_path):
    """A valid Bearer token returns the device record."""
    store = _store(tmp_path)
    limiter = RateLimiter()
    token = new_token()
    _add_device(store, token)

    record = authenticate(
        f"Bearer {token}", tokens=store, limiter=limiter, ip="1.2.3.4"
    )
    assert record.device_id == "dev1"


def test_authenticate_rejects_missing_and_malformed(tmp_path):
    """Missing or non-Bearer headers fail with 1001."""
    store = _store(tmp_path)
    limiter = RateLimiter()
    for header in (None, "", "Basic abc", "Bearer   "):
        with pytest.raises(ApiError) as exc:
            authenticate(header, tokens=store, limiter=limiter, ip="1.2.3.4")
        assert exc.value.code == 1001


def test_authenticate_rejects_revoked_and_expired(tmp_path):
    """Revoked and expired devices fail with 1007 / 1006."""
    store = _store(tmp_path)
    limiter = RateLimiter()

    revoked_token = new_token()
    _add_device(store, revoked_token)
    store.revoke("dev1")
    with pytest.raises(ApiError) as exc:
        authenticate(
            f"Bearer {revoked_token}", tokens=store, limiter=limiter, ip="1.2.3.4"
        )
    assert exc.value.code == 1007

    expired_token = new_token()
    store2 = _store(tmp_path)
    store2.add(
        device_id="dev2",
        name="old phone",
        token_hash=hash_token(expired_token),
        expires_at=int(time.time() - 10),
    )
    with pytest.raises(ApiError) as exc:
        authenticate(
            f"Bearer {expired_token}", tokens=store2, limiter=limiter, ip="1.2.3.4"
        )
    assert exc.value.code == 1006


def test_auth_failures_are_rate_limited_per_ip(tmp_path):
    """After 10 bad tokens in a minute the IP gets 1005 instead."""
    store = _store(tmp_path)
    limiter = RateLimiter()
    for _ in range(10):
        with pytest.raises(ApiError):
            authenticate("Bearer nope", tokens=store, limiter=limiter, ip="1.2.3.4")
    with pytest.raises(ApiError) as exc:
        authenticate("Bearer nope", tokens=store, limiter=limiter, ip="1.2.3.4")
    assert exc.value.code == 1005

    # A different IP is unaffected.
    with pytest.raises(ApiError) as exc:
        authenticate("Bearer nope", tokens=store, limiter=limiter, ip="5.6.7.8")
    assert exc.value.code == 1001
