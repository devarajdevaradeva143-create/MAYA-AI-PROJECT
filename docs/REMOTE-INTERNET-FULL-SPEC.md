# MAYA AI 3.0.0 — Internet Remote Connection

**Status:** Phase 1 in progress (uncommitted)
**Last updated:** 2026-12-02
**Owner:** MAYA AI Project

This document has two parts:

1. **Full feature specification** — architecture, security, protocol, tunnel,
   permissions, phases, tests, limitations.
2. **Master AI prompt** — copy-paste handoff for another AI to continue or
   implement the feature.

A shorter prompt also exists at `docs/REMOTE-INTERNET-AI-PROMPT.md`.

---

# Part 1 — Full Feature Specification

## 1. Executive summary

MAYA AI Internet Remote lets an Android phone securely use a Windows laptop
running MAYA AI from a different network, without same Wi-Fi and without a
third-party remote-access service.

The Windows laptop is the authoritative MAYA main server. It owns MAYA AI Core,
authentication, permissions, command execution, and audit. The Android phone is
the client. The phone also runs a small control server so the laptop can request
screen/input access, which the phone user must approve.

Connectivity is a direct WebRTC data-channel session. Public STUN is used only
for address discovery. No TURN server and no data relay exist in v1. Signaling
is either manual (QR/copy-paste) or through an optional tiny WSS helper that
sees only offer/answer messages, never user data.

Existing HTTP and WebSocket APIs are preserved by tunneling raw TCP through the
data channel and exposing localhost proxies on each device.

## 2. Goals and non-goals

### Goals

- Connect phone and laptop across different internet networks.
- Keep the laptop as the single source of truth for MAYA AI.
- Secure pairing, mutual device authentication, encrypted transport.
- Real-time chat, monitoring, screen, input, and file operations.
- Per-device permission scopes, revocation, and audit.
- Reuse the existing LAN features and APIs.
- Work with no paid certificate and no data relay.
- Keep internet remote disabled by default.

### Non-goals for v1

- No TURN relay or cloud data path.
- No unattended always-on remote access in manual mode.
- No browser-based client.
- No multi-user accounts; one owner, multiple paired devices.
- No custom cryptography.
- No replacement of the existing LAN pairing flow.
- No iOS client.

## 3. User experience

### 3.1 First pairing on the same Wi-Fi (existing, unchanged)

1. Laptop shows a PIN and QR code.
2. Phone scans the QR or enters the PIN.
3. Laptop issues a bearer token and stores the device record.
4. Phone stores the token in Android Keystore.

### 3.2 Internet pairing — Mode A (manual)

1. On the laptop, open Settings → Internet Remote → Create Invite.
2. Laptop creates a signed WebRTC offer and shows it as a QR code and text.
3. On the phone, open Internet Connection → Scan QR or Paste Code.
4. Phone verifies the offer signature, expiry, and fingerprint.
5. Phone creates a signed answer and shows it as a QR code and text.
6. On the laptop, paste/scan the answer.
7. Both devices show the same SAS (for example `A1B-2C3`).
8. User confirms the SAS on both devices.
9. The tunnel opens; the phone starts using `127.0.0.1:18420`.

Manual mode requires a fresh offer/answer exchange for every new session and
cannot auto-reconnect after a network change.

### 3.3 Internet pairing — Mode B (helper)

1. Both devices connect to the helper over WSS.
2. The helper creates a short-lived room.
3. Laptop publishes a signed offer; phone fetches and verifies it.
4. Phone publishes a signed answer; laptop verifies it.
5. SAS is shown and confirmed.
6. Tunnel opens directly between the devices.
7. On network change, signaling runs again and the tunnel reconnects.

The helper never receives chat, screen, files, tokens, or tunnel bytes.

### 3.4 Connect and use

Once connected:

- Phone app calls `http://127.0.0.1:18420/api/v1/...`.
- The phone tunnel client opens a stream with target `api`.
- Laptop accepts the stream and connects to `127.0.0.1:8420`.
- Existing FastAPI routes, chat, monitor, screen, files, and WebSockets work
  unchanged.
- Laptop calls `http://127.0.0.1:18421/...` to reach the phone control server
  on `127.0.0.1:8421` through target `phone`.

### 3.5 Phone-side approval

When the laptop requests phone screen or input:

1. `PhoneRemoteHttpServer` creates a pending request.
2. The phone UI observes `pendingRequest` and shows a dialog with the requesting
   device, operation, and scope.
3. User approves or denies.
4. Approval is short-lived and tied to the active session.
5. Denial returns a clear error to the laptop.

### 3.6 Disconnect and revoke

- Disconnect closes data channels, tunnel streams, sockets, and proxies.
- Revoke invalidates the device token, closes active P2P sessions, and notifies
  the phone with reason `revoked`.
- A revoked device must re-pair from scratch.

## 4. Architecture

```
┌──────────────────────────────┐        ┌──────────────────────────────┐
│ Android phone                │        │ Windows laptop               │
│                              │        │                              │
│ MAYA app                     │        │ MAYA desktop app             │
│  ├─ P2pManager               │        │  ├─ P2P service              │
│  ├─ tunnel client            │◄──────►│  ├─ tunnel server            │
│  ├─ local proxy :18420 ──────┼─ api ─►│  ├─ 127.0.0.1:8420 FastAPI   │
│  └─ control server :8421 ◄───┼─ phone─┤  └─ local proxy :18421       │
│                              │        │                              │
└──────────────┬───────────────┘        └──────────────┬───────────────┘
               │                                       │
               │        WebRTC DTLS 1.2                │
               │        data channels                  │
               │        control/chat/files/screen/tunnel
               │                                       │
               └──────── optional WSS helper ──────────┘
                        offer/answer only, no data
```

### Components

| Component | Responsibility |
|---|---|
| Laptop P2P service | Identity, signaling, session lifecycle, approvals, tunnel server |
| Laptop FastAPI | MAYA API, auth, scopes, remote routes, audit |
| Laptop local proxy :18421 | TCP listener that opens `phone` tunnel streams |
| Phone P2pManager | Identity, signaling, session lifecycle, data channels |
| Phone tunnel client | TCP listener :18420 that opens `api` tunnel streams |
| Phone control server :8421 | Existing phone screen/input server |
| Helper (optional) | WSS room + offer/answer exchange only |

## 5. Security model

### 5.1 Identity

- ECDSA P-256 key pair per device.
- Laptop private key in a local JSON file, 0600 best effort.
- Phone private key in Android Keystore.
- Public key encoded as DER SubjectPublicKeyInfo, base64.
- Fingerprint: first 32 hex characters of SHA-256(DER public key).
- Device id: `maya-` + first 12 fingerprint characters.
- Identity rotation requires re-pairing.

### 5.2 Signaling authentication

Every offer and answer is signed. The signature covers a canonical transcript:

```
"maya-p2p-v3"
+ lp(kind)
+ lp(session_id)
+ lp(expiry)
+ lp(sha256(sdp) as hex)
+ lp(public_key)
+ lp(device_id)
+ lp(device_name)
+ lp(offer_hash)
```

`lp(x)` is a 4-byte big-endian length followed by the bytes. The SDP itself is
carried in the payload but only its hash is signed, keeping the transcript
compact.

An answer includes `offer_hash = sha256(offer canonical bytes)`. The offerer
rejects an answer that is not bound to its own offer.

### 5.3 Pairing verification

- Expiry is mandatory (120 seconds).
- Session ids are single-use; replay cache keyed `kind:sid`.
- Fingerprints must match the public key.
- If a peer key is pinned, a different key is rejected with `peer_mismatch`.
- A six-character SAS is shown on both devices for out-of-band confirmation.
- After first successful pairing, the peer public key is pinned.

### 5.4 Transport

- WebRTC data channels use DTLS 1.2.
- This is not TLS 1.3. Do not claim otherwise in UI or docs.
- The DTLS certificate fingerprint is present in the SDP and is protected by
  the signed signaling transcript.
- No application-level encryption is added on top; DTLS is the transport.

### 5.5 Authorization

- Bearer token per paired device.
- Per-device scopes: `chat`, `monitor`, `screen`, `input`, `files`, `admin`.
- Server-side enforcement on every route.
- Phone-side approval for laptop → phone screen/input.
- Existing local confirmation for dangerous desktop actions remains.
- Rate limits on pairing and authentication endpoints.

### 5.6 Threat model

Protects against:

- Passive eavesdropping on the network (DTLS).
- Active MITM during signaling (signatures, SAS, pinning).
- Unauthorized devices (pairing, tokens, scopes).
- Replay of captured signaling codes (expiry, session id, replay cache).
- Arbitrary tunnel targets (receiver allowlist).
- Public source IP access when `lan_only` is enabled.

Does not protect against:

- A compromised laptop or phone.
- A malicious user with an unlocked, paired phone.
- Traffic analysis or metadata leakage.
- Denial of service.
- STUN/helper metadata observation.
- Symmetric NAT or CGNAT failure without TURN.

## 6. Protocol specification

### 6.1 Identity file (laptop)

```json
{
  "v": 3,
  "alg": "ec-p256",
  "device_id": "maya-<fp12>",
  "public_key": "<base64 DER SPKI>",
  "fingerprint": "<32 hex>",
  "private_key": "<base64 DER PKCS8>"
}
```

Validation on load:

- Private key derives the stored public key.
- Fingerprint matches the public key.
- A probe signature verifies.
- Invalid or old files are backed up as `*.v2-<timestamp>.bak` and rotated.

### 6.2 Signal payload

```json
{
  "v": 3,
  "kind": "maya-p2p-offer",
  "type": "offer",
  "sdp": "v=0...",
  "sid": "<random>",
  "exp": 1760000000,
  "did": "maya-...",
  "name": "Devaraj Laptop",
  "pub": "<base64 DER SPKI>",
  "fp": "<32 hex>",
  "sig": "<base64 DER ECDSA>",
  "offer_hash": ""
}
```

Answer rules:

- `kind` is `maya-p2p-answer`.
- `type` is `answer`.
- `offer_hash` is 64 hex characters and matches the local offer.

Rejection codes:

| Code | Meaning |
|---|---|
| `bad_signal` | Wrong kind/type/fields |
| `expired` | Past expiry |
| `replayed` | Session id already used |
| `bad_fingerprint` | Public key and fingerprint disagree |
| `bad_signature` | Signature does not verify |
| `peer_mismatch` | Key differs from the pinned peer |
| `offer_mismatch` | Answer is bound to another offer |
| `sid_mismatch` | Answer session id differs from the offer |

### 6.3 SAS

```
first, second = sorted(DER public keys)
sas = sha256(b"maya-sas-v1" + first + second).hexdigest()[:6].upper()
display = "ABC-DEF"
```

Both devices must show the same value. If they differ, the user must abort.

### 6.4 Tunnel frame

Binary message on the `tunnel` data channel:

```
byte 0      : 1 open | 2 data | 3 close | 4 reset
bytes 1..4  : stream id, uint32 big-endian
bytes 5..8  : payload length, uint32 big-endian
bytes 9..   : payload
```

| Type | Payload | Rules |
|---|---|---|
| OPEN | UTF-8 target | 1–64 chars |
| DATA | Raw TCP bytes | 1–65536 bytes |
| CLOSE | Empty | Graceful end |
| RESET | UTF-8 reason | Max 64 chars |

Stream ids:

- Offerer uses odd ids: 1, 3, 5, ...
- Answerer uses even ids: 2, 4, 6, ...
- Range 1..0x7FFFFFFF.

### 6.5 Tunnel targets

Laptop receiver allowlist:

| Target | Destination |
|---|---|
| `api` | `127.0.0.1:8420` |

Phone receiver allowlist:

| Target | Destination |
|---|---|
| `phone` | `127.0.0.1:8421` |

Anything else returns `RESET "refused"`.

### 6.6 Tunnel lifecycle

```
OPEN -> DATA* -> CLOSE
              -> RESET (error)
```

- TCP EOF maps to CLOSE.
- Socket errors map to RESET.
- Channel close aborts all streams and closes sockets.
- Half-close is not preserved in v1; both directions close after flush.
  HTTP and WebSocket work because they use full-duplex request/response.
- Idle timeout: 120 seconds per stream.
- Max streams: 64 per session.

### 6.7 Backpressure

- Chunk size: 64 KiB.
- High-water mark: 4 MiB per stream.
- Pause socket reads above high water.
- Resume when the data channel reports `bufferedamountlow`.
- Never queue unbounded data.

## 7. Permissions and API

### 7.1 Scopes

| Scope | Allows |
|---|---|
| `chat` | Chat send/receive |
| `monitor` | Status, metrics, events |
| `screen` | Screen frames and streaming |
| `input` | Mouse, keyboard, touch injection |
| `files` | File list, upload, download |
| `admin` | Device management, settings, revoke |

### 7.2 Enforcement

- `DeviceRecord` gains `scopes: list[str]`.
- Pairing response and device listing include scopes.
- Each remote route declares its required scope.
- Missing scope returns HTTP 403 with a stable error code.
- Revocation closes active tunnel streams and P2P sessions.

### 7.3 API compatibility

- Existing endpoints and field names stay unchanged.
- Additive fields only.
- `docs/API-CONTRACT.md` is updated for new fields.
- Existing LAN clients must not need changes.

## 8. Configuration

Proposed settings under `MAYA AI/config/settings.yaml`:

```yaml
p2p:
  internet:
    enabled: false
    signaling: manual        # manual | helper
    helper_url: ""
    helper_pin: ""
  stun:
    - stun:stun.l.google.com:19302
  turn:
    enabled: false
```

Rules:

- Internet remote defaults to off.
- LAN behavior is identical when off.
- STUN URLs are configuration, not hardcoded in UI code.
- TURN stays disabled in v1; code can remain for the future.
- Helper credentials are not secrets in v1 because the helper carries no data,
  but the helper URL and pinned certificate must be configurable.

## 9. Failure modes and user messages

| Machine code | User message |
|---|---|
| `expired` | This code has expired. Create a new one. |
| `replayed` | This code was already used. Create a new one. |
| `bad_signature` | This code is not valid. Check that you copied all of it. |
| `bad_fingerprint` | Device identity does not match. Do not continue. |
| `peer_mismatch` | This is a different device than the one you paired with. |
| `offer_mismatch` | The answer does not match this invite. |
| `nat_failed` | Direct connection failed. Your network may need a relay, which v1 does not include. |
| `ice_timeout` | Connection timed out. Try again on a different network. |
| `channel_timeout` | Connected, but the data channel did not open. |
| `refused` | The other device refused this request. |
| `connect_failed` | The target service is not running. |
| `overflow` | Transfer is too fast for this connection. |
| `permission_denied` | This device does not have permission for that action. |
| `revoked` | This device was removed. Pair again. |
| `helper_unavailable` | Signaling helper is offline. Use manual mode. |

Never show SDP, stack traces, tokens, or private keys in UI. Logs contain
metadata only.

## 10. Limits

| Limit | Value |
|---|---|
| Signaling TTL | 120 s |
| ICE gathering wait | 12 s |
| Channel open timeout | 15 s |
| Tunnel chunk | 64 KiB |
| Max streams per session | 64 |
| Per-stream buffer | 4 MiB |
| Idle stream timeout | 120 s |
| Max tunnel target | 64 chars |
| Max reset reason | 64 chars |

## 11. Current implementation status

### 11.1 Completed and verified earlier

- Packaged desktop voice root cause fixed; Kuyil TTS, Whisper STT, tests pass.
- Existing LAN remote server, auth, pairing, remote routes, events WebSocket,
  Windows P2P service, mobile P2P manager, pairing UI, token vault, and settings
  inspected.
- User decisions collected: no relay, no certificate, both manual and helper
  signaling, direct-first, Android 16, phone-side approval.
- Baseline P2P tests before Phase 1: 9 passed.

### 11.2 Phase 1 work in progress (uncommitted)

Modified:

- `JARVIS/custom/tools/p2p.py`
- `JARVIS/custom/tests/test_p2p.py`

Implemented in `p2p.py`:

- `VERSION = 3`, `IDENTITY_VERSION = 3`, `IDENTITY_ALG = "ec-p256"`.
- `CHANNELS` includes `tunnel`.
- ECDSA P-256 `Identity` with `sign()` and `verify()`.
- `IdentityStore` validates and migrates old identity files.
- Signed signaling: `build_signal`, `encode_signal`, `decode_signal`.
- Replay cache keyed `kind:sid`; `reset_replay_cache()`.
- `short_auth_string` SAS.
- `P2PSession` rewritten:
  - offerer-only channel creation,
  - answerer binds via `ondatachannel`,
  - binary tunnel channel,
  - `send_raw`, `buffered_amount`, `wait_channel_open`,
  - `on_binary`, `on_peer`, `on_message`,
  - peer pinning,
  - no fake connected state.
- Tunnel codec: open/data/close/reset, 9-byte header, 64 KiB max, odd/even ids.

Tests rewritten but **not yet run**. Before the rewrite, 7 passed and 2 failed
because old tests used unsigned v2 payloads.

### 11.3 Known gaps

- Phase 1 tests not verified after rewrite.
- Windows tunnel server not implemented.
- FastAPI scopes not implemented.
- Android persistent identity and tunnel client not implemented.
- Mobile P2P manager not wired to UI.
- Phone approval dialog not implemented.
- Helper signaling not implemented.
- PyInstaller spec may miss `aiortc`/`av` collection.
- Old WAN relay UI still present.
- `docs/WAN-REMOTE-DESIGN.md` is legacy and must be marked superseded.

## 12. Roadmap and acceptance criteria

### Phase 0 — Verify

- Run `git status`, `git diff`, read P2P files, run tests.
- Report actual results before editing.

### Phase 1 — P2P core

- Fix all failures without weakening tests.
- All P2P tests pass.
- Import works without aiortc.
- LAN behavior unchanged.

### Phase 2 — Windows tunnel server

- Loopback listener `127.0.0.1:18421` opens `phone` streams.
- Receiver allowlist and `api` destination.
- Backpressure, idle timeout, stream limits.
- Unit tests with fake channels and localhost sockets.
- No leaks after close.

### Phase 3 — FastAPI scopes

- Device scopes stored and returned.
- Every route enforces its scope.
- Revocation closes tunnel and P2P session.
- Tests for missing scope, wrong device, revoked token, revoke mid-session.

### Phase 4 — Android tunnel client

- Keystore P-256 identity.
- Kotlin tunnel codec matches Python byte vectors.
- Proxy `127.0.0.1:18420` reaches laptop API.
- Reverse path reaches phone `8421`.
- Foreground service with correct Android 16 type.
- No global cleartext.

### Phase 5 — UI

- Windows P2P card with invite, answer, status, SAS, disconnect, revoke.
- Phone Internet screen with scan/paste, status, SAS, disconnect.
- Phone approval dialog wired to `pendingRequest`.
- Clear error messages.

### Phase 6 — Optional helper

- WSS rooms, TTL, rate limit.
- Offer/answer only.
- Auto reconnect.
- Manual mode still works when helper is down.

### Phase 7 — Hardening and report

- PyInstaller collects aiortc/av; packaged app tested.
- Full automated suite passes.
- Manual real-network matrix executed.
- `docs/P2P-REMOTE-TEST-REPORT.md` complete.

## 13. Test matrix

### Automated

| Area | Cases |
|---|---|
| Pairing | valid PIN/QR, wrong PIN, expired invite, replay, tampered SDP, unknown pinned key |
| Authentication | valid signature, wrong key, wrong kind, offer-hash mismatch, expired signal |
| Encryption | DTLS fingerprint present, no plaintext tunnel claim, TLS 1.3 not claimed |
| Internet connectivity | STUN host/srflx candidates, cross-network success, symmetric NAT clear failure |
| Direct connection | selected pair is direct, no relay candidate |
| Reconnection | helper reconnect, manual requires new exchange |
| Disconnect | channels, streams, sockets, UI state closed |
| Permissions | each scope allows, missing scope 403, revoke mid-session |
| Unauthorized | no token 401, wrong device 401/403, public IP rejected when lan_only |
| Tunnel | malformed frames, unknown target, oversized data, duplicate stream id |
| Relay | N/A in v1, documented |

### Manual real-network matrix

- Same Wi-Fi regression.
- Phone mobile data → laptop home Wi-Fi.
- Phone hotspot → laptop Wi-Fi.
- Symmetric NAT/CGNAT failure.
- Revoke during active screen session.
- Wrong PIN, expired code, replayed code, tampered offer.
- Permission denied and phone approval denied.
- Disconnect/reconnect.
- App restart and laptop reboot.
- Packaged Windows app, not source run.

### Report

`docs/P2P-REMOTE-TEST-REPORT.md` must contain:

- Environment and versions.
- Network topology.
- Test case table: id, steps, expected, actual, status, evidence.
- Security notes and limitations.
- Known failures with root cause.
- Explicit "not tested" list.

## 14. Limitations and risks

1. **DTLS 1.2, not TLS 1.3.** WebRTC does not provide TLS 1.3 transport.
2. **No TURN.** Symmetric NAT and some CGNAT networks will fail.
3. **Manual mode is not unattended.** A fresh exchange is required per session.
4. **No automatic reconnect in manual mode.** Helper mode is required.
5. **STUN dependency.** Public STUN must be reachable.
6. **Helper metadata.** The helper sees connection timing and device names if
   sent; it must not receive SDP contents beyond what is required, and never
   user data.
7. **Endpoint compromise.** A compromised device bypasses all transport
   security.
8. **Android background limits.** Long-lived connections need a correct
   foreground service type and user-visible notification.
9. **Packaging.** `aiortc` and `av` have native dependencies; PyInstaller must
   collect them explicitly.
10. **Legacy WAN code.** Existing relay/TLS skeleton is unused and must not be
    presented as working.

## 15. File map

| File | Role |
|---|---|
| `JARVIS/custom/tools/p2p.py` | P2P core, identity, signaling, tunnel codec |
| `JARVIS/custom/tests/test_p2p.py` | P2P tests |
| `JARVIS/custom/server/auth.py` | Device records, tokens, revocation |
| `JARVIS/custom/server/pair.py` | PIN/QR pairing |
| `JARVIS/custom/server/routes/remote.py` | Remote session/screen/input/files |
| `JARVIS/custom/server/models.py` | API models |
| `JARVIS/custom/config.py` | Settings loader |
| `WINDOWS .../app/services/p2p_service.py` | Windows P2P facade |
| `WINDOWS .../app/services/server_service.py` | uvicorn lifecycle |
| `WINDOWS .../app/services/phone_remote_client.py` | Laptop → phone client |
| `WINDOWS .../app/ui/pages/settings_page.py` | Settings UI |
| `MOBILE .../p2p/P2pManager.kt` | Mobile WebRTC session |
| `MOBILE .../p2p/P2pSignal.kt` | Mobile signaling codec |
| `MOBILE .../p2p/P2pModels.kt` | Mobile models |
| `MOBILE .../service/PhoneRemoteHttpServer.kt` | Phone server, approvals |
| `MOBILE .../data/remote/ConnectionRepository.kt` | Connection flow |
| `MOBILE .../data/remote/ApiClient.kt` | HTTP client |
| `MOBILE .../data/secure/TokenVault.kt` | Keystore secret storage |
| `docs/API-CONTRACT.md` | API contract |
| `docs/WAN-REMOTE-DESIGN.md` | Legacy WAN design |
| `docs/P2P-REMOTE-TEST-REPORT.md` | Test report (to create) |
| `JARVIS/mayaai.spec` | PyInstaller spec |

## 16. Glossary

| Term | Meaning |
|---|---|
| Offer/Answer | WebRTC session negotiation messages |
| SDP | Session Description Protocol payload |
| ICE | NAT traversal candidate gathering |
| STUN | Address discovery only, no relay |
| TURN | Relay server, not used in v1 |
| DTLS | Encryption used by WebRTC data channels |
| SAS | Short Authentication String shown to users |
| Pin | Stored peer public key |
| Scope | Per-device permission |
| Tunnel | Raw TCP multiplexed over a data channel |

---

# Part 2 — Master AI Prompt

Copy the block below into another AI to continue the implementation.

````text
You are the lead engineer implementing "MAYA AI 3.0.0 Internet Remote Connection"
in an existing production codebase. Work autonomously, but inspect before editing.
This is a real security-sensitive feature, not a demo.

============================================================
1. MISSION
============================================================
Enable an Android phone to securely control and use a Windows laptop running
MAYA AI from a different internet network, without same Wi-Fi, without a data
relay, and without third-party remote-access software.

The Windows laptop is the authoritative MAYA main server. The phone is the
client. The laptop owns MAYA AI Core, authentication, permissions, command
execution, and audit. The phone owns its own control server for laptop -> phone
screen/input.

All existing LAN features must continue to work exactly as before.

============================================================
2. REPOSITORY AND ENVIRONMENT
============================================================
Root: C:\Users\devar\Desktop\MAYA AI PROJECT
OS: Windows, PowerShell

Layout:
  JARVIS/                       Python engine + FastAPI server
  JARVIS/OpenJarvis/            Upstream engine - READ ONLY, NEVER EDIT
  JARVIS/custom/                Our Python code
  JARVIS/custom/server/         FastAPI app, auth, pairing, routes
  JARVIS/custom/tools/          P2P core and tools
  JARVIS/custom/tests/          pytest suite
  WINDOWS APPLICATION/windows/  PySide6 desktop app, runs uvicorn in-process
  MOBILE APPLICATION/           Android Kotlin app (Compose, Android 16 / API 36)
  MAYA AI/config/settings.yaml  Runtime config
  docs/                         API contract, design docs, test reports

Python venv:
  C:\Users\devar\Desktop\MAYA AI PROJECT\WINDOWS APPLICATION\windows\.venv\Scripts\python.exe
Installed and expected: aiortc 1.17.0, av 18.1.0, cryptography 45.0.3, aioice,
pylibsrtp, websockets, qrcode. Python 3.11-3.13.

Run Python tests from inside JARVIS/ so pytest pythonpath works:
  cd "C:\Users\devar\Desktop\MAYA AI PROJECT\JARVIS"
  & "C:\Users\devar\Desktop\MAYA AI PROJECT\WINDOWS APPLICATION\windows\.venv\Scripts\python.exe" -m pytest custom/tests -q

Android build:
  cd "C:\Users\devar\Desktop\MAYA AI PROJECT\MOBILE APPLICATION"
  .\gradlew.bat assembleDebug

============================================================
3. NON-NEGOTIABLE RULES
============================================================
1. Never modify JARVIS/OpenJarvis/. Only JARVIS/custom/ is ours.
2. No custom cryptography. Use `cryptography` (Python) and Android Keystore/JCA.
3. No hardcoded secrets. Config in MAYA AI/config/settings.yaml, secrets in .env.
4. No third-party remote-access apps, no ngrok, no cloud data relay.
5. Do not break or rewrite working LAN code. Additive changes first.
6. Internet P2P stays behind a feature flag, default OFF.
7. Do not commit or push unless the user explicitly asks. There are local-only
   voice commits e689193, 5831b4f, 1f951aa that must not be pushed.
8. Keep data channels `control`, `chat`, `files`, `screen` working. Add `tunnel`.
9. API contract is additive only; never rename existing fields.
10. If a requirement is impossible, stop and explain with evidence. Do not
    silently weaken security or fake test results.

============================================================
4. LOCKED ARCHITECTURE DECISIONS
============================================================
Transport:
- Direct WebRTC data channels between phone and laptop.
- Public STUN only in v1. No TURN, no relay, no third-party data path.
- WebRTC DTLS 1.2 provides transport encryption. This is NOT TLS 1.3.
- Peer authentication is application-level ECDSA P-256 signatures.

Signaling:
- Mode A: manual QR or copy/paste offer + answer.
- Mode B: optional tiny WSS signaling helper that exchanges ONLY offer/answer
  and presence. It must never see chat, screen, files, or tunnel bytes.
- Both modes produce the same tunnel and security behavior.
- Data path is always direct.

Identity:
- Persistent ECDSA P-256 per device.
- Phone private key in Android Keystore.
- Laptop private key in a local JSON file, 0600 best effort.
- Fingerprint = first 32 hex chars of SHA-256(DER SubjectPublicKeyInfo).
- Device id = "maya-" + first 12 hex chars of fingerprint.
- Pin the peer public key after first successful pairing. Reject a different
  key later unless the user explicitly unpairs/repairs.

Pairing:
- Signed offer/answer with expiry, session id, and offer-hash binding.
- Show a short SAS on both devices for out-of-band confirmation.
- Wrong PIN, expired code, replayed code, tampered offer, unknown key must all
  fail with distinct, user-visible errors.

Permissions:
- Per-device scopes stored on DeviceRecord.
- Scopes: chat, monitor, screen, input, files, admin.
- Enforce every scope server-side in the relevant route. Never trust the client.
- Phone-side approval is required for laptop -> phone control (screen/input).
- Dangerous desktop actions (cmd.run, app.open) keep their existing local
  confirmation. Do not remove that gate.

Tunnel:
- TCP over the `tunnel` WebRTC data channel.
- Localhost proxies so existing HTTP/WebSocket APIs and UI remain unchanged.
    Phone 127.0.0.1:18420  -> laptop 127.0.0.1:8420  target "api"
    Laptop 127.0.0.1:18421 -> phone  127.0.0.1:8421  target "phone"
- Bind 127.0.0.1 only. Never 0.0.0.0.
- Receiver allowlist only. No arbitrary host/port forwarding.
- Reuse the same tunnel for HTTP and WebSocket; raw TCP passthrough handles both.

Feature flags and settings:
- Internet P2P default off.
- LAN behavior must be byte-for-byte unchanged when the flag is off.
- Existing unused WAN relay UI must be hidden or disabled in v1. Keep relay code
  for a future version.

Documented limitations:
- DTLS 1.2, not TLS 1.3.
- Symmetric NAT / CGNAT may fail without TURN.
- Manual mode needs a fresh exchange each session and cannot auto-reconnect
  after a network change. Helper mode can.
- Public STUN discovers addresses only; it never relays data.

============================================================
5. CURRENT STATE - VERIFY, DO NOT ASSUME
============================================================
A previous agent started Phase 1 and stopped. Changes are UNCOMMITTED.
First run:
  cd "C:\Users\devar\Desktop\MAYA AI PROJECT"
  git status
  git diff
  git log -1 --oneline

Modified files expected:
  JARVIS/custom/tools/p2p.py
  JARVIS/custom/tests/test_p2p.py

p2p.py currently contains (verify against the real file):
- VERSION = 3, IDENTITY_VERSION = 3, IDENTITY_ALG = "ec-p256"
- CHANNELS = ("control", "chat", "files", "screen", "tunnel")
- ECDSA P-256 Identity with sign()/verify(), DER keys, base64
- IdentityStore.load_or_create() validates the private key and migrates old
  Ed25519 files by renaming to *.v2-<timestamp>.bak, then generates a new key
- Signed signaling: build_signal, encode_signal, decode_signal -> Signal
- Canonical bytes:
    b"maya-p2p-v3" + lp(kind) + lp(sid) + lp(exp) + lp(sha256(sdp) hex)
    + lp(pub) + lp(did) + lp(name) + lp(offer_hash)
  where lp(x) = 4-byte big-endian length + bytes(x)
- Signal JSON: v, kind, type, sdp, sid, exp, did, name, pub, fp, sig, offer_hash
- SIGNAL_TTL_SECONDS = 120
- In-memory replay cache keyed "<kind>:<sid>"; reset_replay_cache() for tests
- short_auth_string(pub_a, pub_b) -> "ABC-DEF" SAS
- P2PSession: offerer-only channel creation, answerer binds via ondatachannel,
  tunnel channel is binary, other channels keep 4-byte length-prefixed JSON,
  send_raw(), buffered_amount(), wait_channel_open(), on_binary/on_peer/on_message,
  peer pinning, no fake "connected" state
- Tunnel codec:
    TUNNEL_OPEN=1, TUNNEL_DATA=2, TUNNEL_CLOSE=3, TUNNEL_RESET=4
    header: type u8 | stream_id u32 BE | length u32 BE
    max payload 64 KiB, max target 64 chars, stream ids 1..0x7FFFFFFF
    encode_tunnel_open/data/close/reset, decode_tunnel_frame, tunnel_stream_ids
    stream id parity: offerer odd, answerer even

test_p2p.py currently contains tests for identity, migration, signing, invite,
tamper, expiry, replay, pinning, offer-hash, SAS, framing, file chunks, tunnel
codec, fake-aiortc session, sid mismatch, missing aiortc, TURN credentials.

IMPORTANT: the rewritten test file has NOT been run. Before the rewrite the
suite was 7 passed, 2 failed due to old unsigned v2 payloads. Run it first and
report the actual result before changing anything.

Known existing code:
  JARVIS/custom/server/auth.py                  DeviceRecord, token store, revocation
  JARVIS/custom/server/pair.py                  PIN/QR pairing, token issuance
  JARVIS/custom/server/routes/remote.py         remote session/screen/input/files
  JARVIS/custom/server/models.py                Pydantic API models
  JARVIS/custom/config.py                       settings loader
  WINDOWS .../app/services/p2p_service.py       Windows P2P facade, approval queue
  WINDOWS .../app/services/server_service.py    uvicorn lifecycle, app state
  WINDOWS .../app/services/phone_remote_client.py laptop -> phone client
  WINDOWS .../app/ui/pages/settings_page.py     existing P2P/WAN UI
  MOBILE .../p2p/P2pManager.kt                  mobile WebRTC session
  MOBILE .../p2p/P2pSignal.kt                   mobile offer/answer codec
  MOBILE .../p2p/P2pModels.kt                   mobile P2P models
  MOBILE .../service/PhoneRemoteHttpServer.kt   phone server, pending approval
  MOBILE .../data/remote/ConnectionRepository.kt connection/health flow
  MOBILE .../data/remote/ApiClient.kt           OkHttp/Retrofit factory
  MOBILE .../data/secure/TokenVault.kt          Keystore-backed secret pattern
  docs/WAN-REMOTE-DESIGN.md                     old WAN design; mark legacy
  docs/API-CONTRACT.md                          additive API contract

Current LAN flow:
  Phone -> http://<laptop-ip>:8420/api/v1/  (FastAPI)
  Laptop -> http://<phone-ip>:8421/          (phone control server)
  server.lan_only=true rejects public source IPs
  server.wan.enabled=false; relay URL is a placeholder

Known gaps:
- Mobile P2pManager is not wired to any UI.
- PhoneRemoteHttpServer.pendingRequest StateFlow exists but no UI observes it.
- Mobile P2pManager uses a random runtime fingerprint, not a persistent identity.
- Python accept_offer does not verify a peer fingerprint in the old code; the
  new signed flow must.
- Both peers used to create all data channels; the new code fixes that. Verify.
- DeviceRecord has no scopes yet.
- Windows packaging may miss aiortc/av because mayaai.spec lacks collect_all.

============================================================
6. PROTOCOL SPECIFICATION (implement exactly)
============================================================
6.1 Identity file (laptop)
  {
    "v": 3,
    "alg": "ec-p256",
    "device_id": "maya-<fp12>",
    "public_key": "<base64 DER SPKI>",
    "fingerprint": "<32 hex>",
    "private_key": "<base64 DER PKCS8>"
  }
  Reject a file whose private key does not derive the stored public key.
  On migration or corruption, back up and rotate, then require re-pairing.

6.2 Signal payload
  {
    "v": 3,
    "kind": "maya-p2p-offer" | "maya-p2p-answer",
    "type": "offer" | "answer",
    "sdp": "...",
    "sid": "<random session id>",
    "exp": <unix seconds>,
    "did": "<device id>",
    "name": "<device name>",
    "pub": "<base64 DER SPKI>",
    "fp": "<32 hex>",
    "sig": "<base64 DER ECDSA over canonical bytes>",
    "offer_hash": "<64 hex, answers only>"
  }
  Rules:
  - Reject expired signals.
  - Reject fingerprint mismatch.
  - Reject bad signature.
  - Reject replayed kind:sid.
  - Answer must carry sha256(offer canonical bytes) and match the local offer.
  - If a peer key is pinned, reject a different key with "peer_mismatch".
  - Never log SDP, tokens, or private keys.

6.3 SAS
  first, second = sorted(DER public keys)
  sas = sha256(b"maya-sas-v1" + first + second).hexdigest()[:6].upper()
  display as "ABC-DEF". Both devices must show the same value.

6.4 Tunnel frame
  byte 0: 1 open | 2 data | 3 close | 4 reset
  bytes 1-4: stream id u32 BE
  bytes 5-8: payload length u32 BE
  bytes 9..: payload
  OPEN: UTF-8 target name, 1..64 chars
  DATA: raw bytes, 1..65536 bytes
  CLOSE: empty
  RESET: short UTF-8 reason, max 64 chars
  Max concurrent streams: 64 per session (configurable).
  Idle timeout: 120 seconds per stream, configurable.
  On channel close, abort all streams and close their sockets.

6.5 Proxy targets
  Laptop receiver allowlist:
    "api" -> 127.0.0.1:8420
  Phone receiver allowlist:
    "phone" -> 127.0.0.1:8421
  Any other target: RESET "refused".
  Connection refused: RESET "connect_failed".
  Timeout: RESET "timeout".
  Buffer overflow: RESET "overflow".

6.6 Permissions
  DeviceRecord gains scopes: list[str].
  Suggested defaults for a phone: ["chat", "monitor", "screen", "input", "files"].
  Admin-only operations require "admin".
  Enforce in routes, not just UI.
  Revocation must:
  - invalidate tokens,
  - close active tunnel streams,
  - close the P2P session,
  - notify the phone with a clear reason.

============================================================
7. WORK PLAN
============================================================
Phase 0 - Verify
  - git status/diff, read p2p.py and test_p2p.py fully.
  - Run pytest and report exact results.
  - Fix nothing yet. Report what is actually true.

Phase 1 - Finish P2P core
  - Fix all failing tests and real bugs in p2p.py.
  - Do not weaken tests to pass.
  - Add tests for wrong kind, wrong key signature, bad offer_hash length,
    empty/oversized target, close with payload, duplicate stream ids.
  - Acceptance: all P2P tests pass; import works without aiortc; LAN unchanged.

Phase 2 - Windows tunnel server
  - New module JARVIS/custom/tools/p2p_tunnel.py (or equivalent).
  - Async TCP listener on 127.0.0.1:18421 -> target "phone".
  - Receiver: allowlist, connect 127.0.0.1:8420 for "api", pump bytes.
  - Backpressure via bufferedAmount and aiortc "bufferedamountlow".
  - Per-stream buffer caps, idle timeout, max streams.
  - TCP EOF -> CLOSE, error -> RESET, cleanup on channel close.
  - Unit tests with fake channels and real localhost sockets.
  - Wire into WINDOWS .../app/services/p2p_service.py.
  - Acceptance: curl through the proxy reaches a local test server; no leaks
    after close; malformed frames cannot crash the app.

Phase 3 - FastAPI scopes and revocation
  - Add scopes to DeviceRecord and pairing response/device listing.
  - Add scope enforcement dependency in chat, monitor, screen, input, files.
  - Revocation closes tunnel and P2P session.
  - Tests: missing scope -> 403, wrong device -> 401/403, revoked token -> 401,
    revoke during active tunnel -> stream closed.
  - Acceptance: no route trusts client-side permission claims.

Phase 4 - Android tunnel client
  - Persistent P-256 identity in Android Keystore (EC, SHA256withECDSA, DER).
  - Kotlin tunnel codec with byte-vector tests generated from Python.
  - Local ServerSocket proxy 127.0.0.1:18420 -> target "api".
  - Keep phone 127.0.0.1:8421 server; laptop reaches it via target "phone".
  - Wire into P2pManager, keep hidden from UI until Phase 5.
  - Foreground service with the correct Android 16 type. Verify manifest and
    runtime permissions; do not assume dataSync is allowed for long-lived P2P.
  - PrivateNetworkInterceptor already allows 127.0.0.1.
  - Do not enable global cleartext traffic.
  - Acceptance: phone app can call the laptop API through 127.0.0.1:18420;
    laptop can reach phone 8421 through 127.0.0.1:18421.

Phase 5 - UI
  Windows Settings page:
  - Internet P2P card: enable toggle (default off), Create invite (QR),
    paste answer, status, fingerprint/SAS, Disconnect, paired devices, revoke.
  - Hide/disable the old WAN relay card.
  - Clear errors: expired, replay, fingerprint mismatch, peer mismatch,
    NAT failure, channel timeout, permission denied.
  Android:
  - Internet Connection screen: Connect, QR scan (zxing already present),
    paste code, status, SAS confirm, Disconnect.
  - Phone approval dialog observes PhoneRemoteHttpServer.pendingRequest and
    calls approve/deny.
  - Show which scopes are granted and which are missing.
  - Acceptance: a non-technical user can pair and connect without reading logs.

Phase 6 - Optional helper signaling
  - Small WSS service, rooms keyed by session id, TTL, rate limit.
  - Exchanges only offer/answer/presence. No payload logging beyond metadata.
  - Self-signed cert pinned for local testing; production hosting deferred.
  - Auto reconnect on network change by re-running signaling.
  - Feature flag stays off by default.
  - Acceptance: helper down -> manual mode still works; helper never receives
    tunnel bytes.

Phase 7 - Hardening, packaging, report
  - Fix PyInstaller spec: collect_all("aiortc"), collect_all("av"), hidden
    imports, and verify the built app can create a data channel.
  - Run the full automated suite.
  - Execute the manual real-network matrix.
  - Write docs/P2P-REMOTE-TEST-REPORT.md.
  - Acceptance: packaged app works, LAN regression passes, report complete.

============================================================
8. TEST MATRIX
============================================================
Automated:
  Pairing:
  - valid PIN/QR succeeds
  - wrong PIN fails
  - expired invite fails
  - replayed offer/answer fails
  - tampered SDP fails
  - unknown peer key fails when pinned
  Authentication:
  - valid signature accepted
  - wrong key signature rejected
  - wrong expected kind rejected
  - offer-hash mismatch rejected
  - expired signal rejected
  Encryption:
  - DTLS fingerprint present in SDP
  - tunnel bytes are not plaintext on the wire (verify at SDP/DTLS layer;
    do not claim TLS 1.3)
  Internet connectivity:
  - STUN gathering produces host + srflx candidates
  - connection succeeds across two networks when NAT allows
  - symmetric NAT failure returns a clear error
  Direct connection:
  - selected candidate pair is direct, no relay candidate
  Reconnection:
  - helper mode reconnects after network change
  - manual mode requires a new exchange and says so
  Disconnect:
  - user disconnect closes channels, streams, sockets, and UI state
  - laptop sleep/wake does not leave zombie streams
  Permissions:
  - each scope allows its route
  - missing scope returns 403
  - revoke mid-session closes the tunnel
  Unauthorized access:
  - no token -> 401
  - wrong device token -> 401/403
  - public source IP with lan_only -> rejected
  - unknown tunnel target -> RESET "refused"
  Relay:
  - N/A in v1; document why.

Manual real-network matrix:
  - same Wi-Fi (regression)
  - phone mobile data -> laptop home Wi-Fi
  - phone hotspot -> laptop Wi-Fi
  - symmetric NAT / CGNAT failure case
  - revoke during active screen session
  - wrong PIN, expired code, replayed code, tampered offer
  - permission denied, phone approval denied
  - disconnect and reconnect
  - app restart and laptop reboot
  - packaged Windows app, not just source run

Report format:
  docs/P2P-REMOTE-TEST-REPORT.md
  - environment, versions, network topology
  - test case table: id, steps, expected, actual, status, evidence
  - security notes and limitations
  - known failures with root cause
  - explicit "not tested" list

============================================================
9. ERROR HANDLING AND UX
============================================================
Every failure must map to a short user message plus a stable machine code:
  expired, replayed, bad_signature, bad_fingerprint, peer_mismatch,
  offer_mismatch, nat_failed, ice_timeout, channel_timeout, refused,
  connect_failed, overflow, permission_denied, revoked, helper_unavailable.
Never show raw SDP, stack traces, tokens, or private keys in UI.
Log metadata only; redact secrets.
If direct connection fails, explain that the network likely needs TURN and that
v1 does not include a relay. Offer manual retry.

============================================================
10. PERFORMANCE AND LIMITS
============================================================
- Tunnel chunk size 64 KiB.
- Max 64 concurrent streams per session.
- Per-stream send buffer cap 4 MiB; pause reading the socket above it.
- Idle stream timeout 120 s.
- ICE gathering wait 12 s; channel open timeout 15 s.
- Signaling TTL 120 s.
- No unbounded queues. No busy loops. Use asyncio primitives.

============================================================
11. DEFINITION OF DONE
============================================================
- All automated tests pass on Windows.
- Android unit tests pass.
- Manual real-network matrix executed and documented.
- LAN regression suite passes with the internet flag off.
- Feature flag defaults off.
- Packaged Windows app can establish a direct session.
- Revocation works during an active session.
- No secrets, SDPs, or private keys in logs or git.
- docs/P2P-REMOTE-TEST-REPORT.md is complete.
- No changes under JARVIS/OpenJarvis/.
- No commits or pushes unless the user asks.

============================================================
12. FIRST ACTION
============================================================
Do not start coding immediately. First:
1. Run git status, git diff, git log -1 --oneline.
2. Read JARVIS/custom/tools/p2p.py and JARVIS/custom/tests/test_p2p.py fully.
3. Run the pytest command above.
4. Report: actual test results, actual current state, and any mismatch with this
   prompt.
5. Then begin Phase 1 only.

Ask the user only when a decision is genuinely ambiguous or destructive.
Otherwise proceed and report progress in small increments: files changed,
tests run, results, next step.
````

---

## How to use this document

1. Read Part 1 to understand the feature.
2. Copy Part 2 into another AI.
3. The AI must verify the repository first and run the tests before editing.
4. Keep the internet feature flag off until the full test matrix passes.
