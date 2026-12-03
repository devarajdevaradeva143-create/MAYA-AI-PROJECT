# P2P Remote Test Report

- Date: 2026-12-02
- Feature: MAYA AI 3.0.0 Internet Remote — direct WebRTC between Android and Windows
- Transport: WebRTC data channels over DTLS 1.2, public STUN, no relay in the default path
- Verdict: **Automated suites pass. Real cross-network validation is still pending physical devices and two independent networks.**

This report records what was actually executed, what was observed, and what was
not tested. It does not claim that a mobile-data-to-home-Wi-Fi session has been
proven inside this development environment.

## 1. Environment

| Component | Version / path |
|---|---|
| OS | Windows (win32), 64-bit |
| Python | 3.13.18 |
| Test venv | `WINDOWS APPLICATION\windows\.venv\Scripts\python.exe` |
| aiortc | 1.17.0 |
| av | 18.1.0 |
| pylibsrtp | 1.1.0 |
| cryptography | 45.0.3 |
| FastAPI | 0.115.12 |
| websockets | 17.4 |
| PyInstaller | 6.14.0 |
| Android Gradle Plugin | 8.10.1 |
| Kotlin | 2.1.21 |
| Android compile/target SDK | 36 / 36 |
| Android min SDK | 26 |
| Android WebRTC | `org.webrtc:google-webrtc:1.0.43591` |

All Python commands below were run with:

```powershell
$env:MAYA_AI_HOME = "C:\Users\devar\Projectes\MAYA AI PROJECT\MAYA AI"
```

## 2. Automated results

| Suite | Result |
|---|---|
| Core P2P + tunnel + helper (`custom/tests/test_p2p*.py`) | **61 passed** |
| Windows application full suite (`WINDOWS APPLICATION/windows/tests`) | **309 passed** |
| Windows P2P + autostart subset | **17 passed** |
| Full custom suite (`custom/tests`, embeddings included) | **486 passed, 1 skipped, 3 failed** (all 3 unrelated; see §12) |
| Android JVM unit tests (`:app:testDebugUnitTest`) | **72 passed, 0 failed, 0 ignored** |
| Android debug APK build (`:app:assembleDebug`) | **BUILD SUCCESSFUL** |
| Windows PyInstaller build (`mayaai.spec`) | **Build complete** |
| Frozen executable launch smoke test | **Stayed alive for 20 s** |

The 61 P2P tests are the authoritative result for this feature. The full custom
suite ran before the pinning/replay tests were added; the P2P suites were rerun
afterwards and passed.

Commands:

```powershell
# Core P2P, tunnel, helper
python -m pytest custom/tests/test_p2p.py custom/tests/test_p2p_tunnel.py `
  custom/tests/test_p2p_helper.py -q

# Windows application
python -m pytest tests -q

# Android
.\gradlew.bat :app:testDebugUnitTest --console=plain
.\gradlew.bat :app:assembleDebug --console=plain

# Windows package
python -m PyInstaller --noconfirm --clean mayaai.spec
```

## 3. Pairing

| Case | Where | Result |
|---|---|---|
| Invite encode/decode, fingerprint and expiry validation | `test_p2p.py::test_invite_roundtrip_and_validation` | Passed |
| Valid PIN returns a token, only the hash is stored | `test_server_auth.py::test_valid_pin_returns_token_and_stores_only_hash` | Passed |
| Wrong PIN increments a counter and locks out | `test_server_auth.py::test_wrong_pin_counts_and_locks_out` | Passed |
| Expired PIN returns `1004` | `test_server_auth.py::test_expired_pin_returns_1004` | Passed |
| QR/claim can be used only once | `test_server_auth.py::test_qr_claim_is_single_use` | Passed |
| Phone pair/QR/refresh/revoke calls | Android `PairingRepositoryTest` | Passed |
| Signed offer → signed answer → connected session | `test_p2p.py::test_manual_offer_answer_and_send`, `test_real_loopback_offer_answer_connects_directly` | Passed |
| Same SAS on both sides | `test_p2p.py::test_short_auth_string_is_stable_and_symmetric`; real loopback asserts equality | Passed |
| Android canonical/SAS compatibility with Python | `P2pCanonicalTest` (3 tests, vectors generated from Python) | Passed |

Not covered automatically: scanning a QR code with the phone camera, comparing
the SAS on two physical screens, and completing the pairing UI flow on a phone.
These are in the manual matrix.

## 4. Authentication

| Case | Test | Result |
|---|---|---|
| P-256 identity survives restart | `test_identity_persists_locally` | Passed |
| Sign/verify round trip | `test_identity_signs_and_verifies` | Passed |
| Old identity file is migrated | `test_identity_migrates_old_file` | Passed |
| Tampered SDP is rejected | `test_tampered_sdp_is_rejected` | Passed |
| Expired signal is rejected | `test_expired_signal_is_rejected` | Passed |
| Replayed signal is rejected | `test_replayed_signal_is_rejected` | Passed |
| Unknown pinned key is rejected | `test_peer_pinning_rejects_unknown_key` | Passed |
| Answer must match the offer hash | `test_answer_must_match_offer_hash` | Passed |
| Wrong signal kind is rejected | `test_wrong_expected_kind_is_rejected` | Passed |
| Signature from a different key is rejected | `test_signature_from_a_different_key_is_rejected` | Passed |
| Answer requires a full offer hash | `test_answer_requires_a_full_offer_hash` | Passed |
| Answer SID mismatch is rejected | `test_answer_sid_mismatch_is_rejected` | Passed |
| Signed offer binds the peer fingerprint and device id | `test_signed_offer_verifies_and_binds_peer` | Passed |
| Peer pin is persisted and a different key is rejected until unpair | `test_peer_pin_persists_and_rejects_a_different_key` | Passed |
| Corrupt/self-inconsistent pin file is ignored | `test_peer_pin_store_ignores_corrupt_files` | Passed |
| Android rejects a replayed offer | `P2pSignalTest.replayedOfferIsRejected` | Passed |
| Android accepts the pinned key and rejects a different one | `P2pSignalTest.matchingPinIsAcceptedAndDifferentPinIsRejected` | Passed |

The signed transcript binds the offer hash, SID, kind, device id, public key,
fingerprint, and SDP hash. The private key is never placed in a signaling
payload. The Windows side publishes its SAS through `status()` and the Settings
page; the phone shows the same SAS on the pairing screen.

Peer-key pinning is now end-to-end: the first verified signal stores the peer's
P-256 key (Windows: `memory/offline/devices/p2p_peer.json`; Android: DataStore),
and later sessions reject a different key with `peer_mismatch` / "different
device". Revoking the phone on Windows clears the pin; the Android pairing screen
has an explicit "Forget pinned peer key" action. Pinning is trust-on-first-use:
the SAS still has to be compared out of band to catch a first-contact MITM.

## 5. Encryption

| Claim | Evidence | Result |
|---|---|---|
| WebRTC DTLS is active | Real-aiortc offer SDP contains `a=fingerprint:sha-256`; the loopback tunnel opens and carries bytes | Passed |
| Signaling is signed, not plaintext-trusted | ECDSA P-256 signatures over a canonical transcript; tamper/expiry/replay tests | Passed |
| No application-level plaintext fallback | Tunnel frames travel only on the `tunnel` data channel; no HTTP/TCP clear path is created | Verified by code and tests |
| No TLS 1.3 claim | Documentation and report state DTLS 1.2 only | Verified |

Not tested: packet capture or TLS inspection to prove that every byte on the
wire is DTLS-encrypted. This is inherent to the WebRTC stack, but it was not
independently measured. No app-layer encryption is added on top by design.

## 6. Internet connectivity and direct connection

| Case | Test / evidence | Result |
|---|---|---|
| STUN is passed into the real `RTCConfiguration` | `test_new_pc_opens_against_real_aiortc` | Passed |
| Custom STUN URL is preserved | `test_new_pc_wraps_ice_servers_in_rtc_configuration` | Passed |
| TURN is off by default; enabling it without credentials fails closed | `test_turn_requires_env_credentials` | Passed |
| Real aiortc loopback: offer/answer, DTLS fingerprint, direct host candidate, open tunnel, binary frame round trip | `test_real_loopback_offer_answer_connects_directly` | Passed |
| No relay candidate in the generated SDP | The same loopback test asserts no `typ relay` candidate | Passed |
| Facade reports `relay: False` | `test_offer_answer_and_permission_gate` | Passed |

The loopback test proves the direct code path works with the real aiortc
implementation. It does **not** prove NAT traversal. A loopback candidate is not
a substitute for a server-reflexive (`srflx`) candidate obtained from a public
STUN server across two networks.

Real STUN reachability, CGNAT, symmetric NAT, and carrier firewalls remain
manual checks.

## 7. Reconnection and disconnect

| Case | Test | Result |
|---|---|---|
| A dropped peer is reported as `failed` | `test_disconnect_and_reconnect_rebuilds_a_fresh_peer` | Passed |
| A new offer tears down the dead peer and creates fresh channels | Same test | Passed |
| Helper room can be reused after both peers leave | `test_room_can_be_reused_after_both_peers_leave` | Passed |
| Closing and creating a new offer works | `test_close_stops_the_loop_and_allows_a_new_offer` | Passed |
| Revoking a device clears its saved pin even after a restart | `test_revoke_clears_a_persisted_pin_even_without_a_live_session` | Passed |
| Android does not report `CONNECTED` on answer text alone | `P2pManager` waits for the ICE/DTLS observer | Code-reviewed; device test pending |
| Tunnel bridge can restart after stop | `test_bridge_can_restart_after_stop` | Passed |
| Peer EOF / reset / malformed frame close the local socket | `test_remote_eof_sends_close_and_drops_the_stream`, `test_peer_close_stops_the_local_socket`, `test_peer_reset_drops_the_local_socket`, `test_handle_binary_rejects_malformed_frames` | Passed |
| Idle streams are reaped | `test_idle_streams_are_reaped` | Passed |
| Local client is dropped when the channel closes | `test_local_client_is_dropped_when_the_channel_is_closed` | Passed |

**Limitation:** there is no automatic network-change reconnect. A failed session
requires a new signed offer/answer exchange. The helper allows the same room to
be reused, but the user must trigger the new exchange. This is narrower than the
automatic reconnect step described in the design spec; it is recorded here
rather than hidden.

## 8. Permissions and unauthorized access

| Case | Test | Result |
|---|---|---|
| Chat scope required | `test_missing_chat_scope_is_forbidden` | Passed |
| Screen scope required to start remote screen | `test_missing_screen_scope_blocks_remote_start` | Passed |
| Revoking another device requires `admin` | `test_revoke_requires_admin_for_other_devices` | Passed |
| Self-revoke is allowed without `admin` | `test_revoke_self_is_allowed_without_admin` | Passed |
| Revoke invalidates the token | `test_revoke_invalidates_the_token` | Passed |
| Revoke closes the matching live P2P session | `test_revoke_closes_only_the_matching_peer`, `test_revoke_clears_active_remote_session` | Passed |
| No token → 401 | `test_protected_endpoint_requires_token` | Passed |
| Public client rejected while LAN guard is on | `test_public_client_is_rejected` | Passed |
| LAN guard can be disabled deliberately | `test_lan_guard_can_be_disabled` | Passed |
| Refresh from another device id is rejected | `test_refresh_rejects_another_device_id` | Passed |
| Remote control waits for explicit approval | `test_remote_control_waits_for_explicit_approval` | Passed |
| Tunnel requires owner confirmation | `test_tunnel_needs_owner_confirmation` | Passed |
| Tunnel starts on loopback only | `test_tunnel_starts_on_loopback_and_stops` | Passed |
| Unknown pinned key, tampered SDP, replay, expiry | See §4 | Passed |
| Duplicate helper role, short room, bad role, oversized signal | `test_duplicate_role_is_rejected`, `test_short_room_and_bad_role_are_rejected`, `test_oversized_signal_is_rejected` | Passed |

Scope coverage is representative rather than an exhaustive route-by-route
matrix. The critical rule is enforced centrally and tested on chat, screen,
remote, device admin, and revoke paths.

## 9. Tunnel

| Case | Test | Result |
|---|---|---|
| Default bind is `127.0.0.1:18421`; allowlist is `api` → `127.0.0.1:8420` and `phone` → `127.0.0.1:8421` | `test_default_targets_are_loopback_only` | Passed |
| Unknown target refused | `test_open_for_unknown_target_is_refused`, `test_start_rejects_a_target_outside_the_allowlist` | Passed |
| Bidirectional pump | `test_open_pumps_allowlisted_loopback_in_both_directions` | Passed |
| Close/reset/data for unknown stream | `test_peer_close_stops_the_local_socket`, `test_data_for_an_unknown_stream_is_reset` | Passed |
| Duplicate stream id cannot steal the original | `test_duplicate_stream_id_is_reset_without_stealing_the_original` | Passed |
| Concurrent stream limit | `test_concurrent_stream_limit_is_enforced`, `test_listener_refuses_extra_clients_beyond_the_limit` | Passed |
| Backpressure and stalled channel | `test_backpressure_waits_until_the_channel_drains`, `test_stalled_channel_resets_the_stream` | Passed |
| Connect failure is reported as reset | `test_connect_failure_is_reported_as_reset` | Passed |
| Malformed frames | `test_tunnel_rejects_bad_frames`, `test_handle_binary_rejects_malformed_frames` | Passed |
| Stream id parity (offerer odd ids) | `test_listener_forwards_a_local_client_to_the_peer` asserts an odd id; Android `setOfferer()` mirrors the rule | Passed (Python side) |

The tunnel is not a general TCP proxy: the receiver only accepts a name from its
own allowlist, and the listener binds loopback only.

## 10. Packaging and artifacts

### Windows

- PyInstaller one-folder build completed; `dist\mayaai\mayaai.exe` is
  60,934,703 bytes (~58 MB); the full folder is ~1.13 GB.
- `custom.tools.p2p`, `custom.tools.p2p_tunnel`, and `custom.tools.p2p_helper`
  are present in `PYZ-00.toc`.
- `aiortc`, `pylibsrtp`, `av`, `av.libs`, and `cryptography` are present under
  `_internal`.
- The frozen executable started and stayed alive for 20 seconds under
  `QT_QPA_PLATFORM=offscreen`. This is a launch smoke test, not a full UI or
  connection test.
- The Settings page now shows the SAS and peer fingerprint after connection;
  the display path is covered by the service status test, not by a GUI driver.

### Android

- `:app:testDebugUnitTest`: 72 tests, 0 failures.
- `:app:assembleDebug`: success in 2m 43s, 42 tasks.
- APKs produced:
  - `app-universal-debug.apk` — 170,433,468 bytes
  - `app-arm64-v8a-debug.apk` — 91,169,415 bytes
  - `app-x86_64-debug.apk` — 99,915,846 bytes
- The JVM suite covers canonical signaling, SAS/fingerprint parity, signed
  payload verification, replay rejection, peer pinning, pairing repository
  behavior, connection repository behavior, and private-network checks. It
  does **not** exercise Android Keystore signing; that key is hardware-backed
  and needs an emulator/device instrumentation test.

## 11. Manual real-network matrix (not yet run)

These checks require the user's phone and two independent networks. They are
the remaining acceptance gate for the "internet" claim.

| # | Scenario | Expected | Status |
|---|---|---|---|
| 1 | Phone and laptop on the same Wi-Fi | Pair, SAS matches, tunnel opens, API calls work | Not run |
| 2 | Phone on mobile data, laptop on home Wi-Fi | Direct WebRTC connects via STUN; no relay | Not run |
| 3 | Both devices on different networks (e.g. laptop hotspot) | Direct connection or a clear NAT failure | Not run |
| 4 | Symmetric NAT / CGNAT | Clear failure message; no silent relay fallback | Not run |
| 5 | Wi-Fi ↔ mobile handover | Session fails cleanly; new offer/answer reconnects | Not run |
| 6 | Revoke the phone mid-session | Token invalid, live P2P session closed | Not run |
| 7 | QR scan and SAS comparison on physical screens | Same SAS on both; user can confirm or reject | Not run |
| 8 | Helper mode over `wss://` | Offer/answer relayed; tunnel still direct | Not run |
| 9 | Phone calls `http://127.0.0.1:18420/api/v1/...` | Reaches laptop `8420` | Not run |
| 10 | Laptop calls `http://127.0.0.1:18421/...` | Reaches phone `8421` after approval | Not run |

## 12. Known failures (unrelated to P2P)

The full custom suite reported three failures. None is in the P2P code.

1. `custom/tests/test_embeddings.py::test_available_never_downloads`
   - Expected available to be false with no model cache; the environment still
     reports a cached/model path. Pre-existing and already known; the test is
     skipped/excluded in P2P runs.
2. `custom/tests/test_engine.py::test_list_models`
   - Real Lemonade engine was not reachable; the model list was empty.
3. `custom/tests/test_engine.py::test_chat_real_reply`
   - Real engine call timed out (`[engine error] timed out`).

The engine tests depend on a running local Lemonade service. The P2P suites and
the Windows suite do not import or require it.

## 13. Limitations and explicit "not tested"

1. **DTLS 1.2, not TLS 1.3.** WebRTC does not provide TLS 1.3 transport here.
2. **No TURN.** Symmetric NAT, CGNAT, and restrictive carrier firewalls can
   fail. This is expected in v1, not a silent fallback.
3. **No automatic reconnect.** A new signed offer/answer is required after a
   network change. Helper rooms can be reused, but the exchange is explicit.
4. **Pinning is TOFU.** The first signed key is pinned and later keys are
   rejected, but a first-contact MITM is only caught by comparing the SAS.
5. **Manual signaling is not unattended.** A fresh QR/copy-paste exchange is
   needed for every session.
6. **Public STUN dependency.** If STUN is unreachable, direct connectivity is
   not established.
7. **Helper metadata.** The helper sees connection timing, room ids, and any
   device names sent in signaling. It never receives chat, screen, files,
   tokens, or tunnel bytes.
8. **Endpoint compromise.** A compromised phone or laptop bypasses transport
   security.
9. **Android background limits.** A long-lived connection needs a foreground
   service with a visible notification; battery/network policy can still kill
   it.
10. **Packaging.** `aiortc`, `av`, and `pylibsrtp` carry native libraries; the
    spec collects them explicitly. The frozen build was launch-tested only.
11. **Android Keystore signing.** JVM tests cannot prove hardware-backed key
    generation/signing. An on-device instrumentation test is still needed.
12. **Laptop private key storage.** It is a local JSON file with `0600`
    best-effort permissions, not Windows DPAPI/CNG. This matches the current
    design but is weaker than the phone's Keystore.
13. **Real internet not proven.** No test in this report used two independent
    networks or a public STUN server. Treat the internet claim as pending the
    manual matrix.

## 14. Conclusion

The direct WebRTC implementation, signed signaling, SAS/pinning, scoped
permissions, revoke handling, loopback tunnel, helper relay, Windows facade, and
Android parity code all pass their automated suites. The Windows package and
Android debug APK build successfully, and the frozen executable launches with
the P2P modules included.

The remaining risk is environmental, not logical: NAT traversal and real
mobile-network behavior cannot be proven on one loopback machine. The manual
matrix in §11 is the final acceptance step.
