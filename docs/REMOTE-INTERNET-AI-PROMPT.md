# MAYA AI Internet Remote — AI Handoff Prompt

Copy everything below into the other AI.

---

You are continuing the "MAYA AI 3.0.0 Internet Remote Connection" feature.

Repository: `C:\Users\devar\Desktop\MAYA AI PROJECT` (Windows, PowerShell)
- `JARVIS/` = Python engine + FastAPI server. Our code is only in `JARVIS/custom/`.
- `WINDOWS APPLICATION/windows/` = PySide6 desktop app.
- `MOBILE APPLICATION/` = Android Kotlin app (Android 16).
- `MAYA AI/config/settings.yaml` = runtime config. Secrets only in `.env`.

## Goal

Let the Android phone securely use the Windows laptop running MAYA AI from a
different internet network. Laptop is the main server; phone is the client.
All existing LAN features must keep working.

## Locked decisions (do not change)

- Direct WebRTC data channels. Public STUN only. No TURN, no relay, no cloud
  data path.
- Two signaling modes: (A) manual QR/copy-paste offer+answer, (B) optional tiny
  WSS helper that exchanges only offer/answer. Data is always direct.
- No paid TLS certificate. WebRTC DTLS 1.2 handles transport encryption.
- Persistent ECDSA P-256 identity per device, signed offer/answer, fingerprint
  and SAS check, key pinning after pairing.
- TCP-over-data-channel tunnel with localhost proxies:
  - Phone `127.0.0.1:18420` -> laptop `127.0.0.1:8420` (target `api`)
  - Laptop `127.0.0.1:18421` -> phone `127.0.0.1:8421` (target `phone`)
- Bind loopback only. Receiver allowlist only. No arbitrary forwarding.
- Per-device scopes (chat, monitor, screen, input, files, admin) enforced
  server-side. Phone-side approval for laptop -> phone control.
- Internet feature flag default OFF. LAN behavior untouched.
- Never edit `JARVIS/OpenJarvis/`. No custom crypto. No hardcoded secrets.
- Do not commit or push unless the user asks.

## Current state

Phase 1 was started and stopped. Changes are uncommitted in:
- `JARVIS/custom/tools/p2p.py`
- `JARVIS/custom/tests/test_p2p.py`

`p2p.py` now has P-256 identity, signed v3 offer/answer, replay protection,
peer pinning, SAS, a binary `tunnel` channel, and a tunnel codec (open/data/
close/reset, 9-byte header, 64 KiB chunks, odd/even stream ids).

The rewritten tests have NOT been run yet. Do not assume they pass.

## Work plan

1. Verify: run `git status`, `git diff`, read both files, run the P2P tests.
   Report actual results before editing.
2. Fix Phase 1 failures without weakening tests.
3. Windows tunnel server + reverse proxy + wire into `p2p_service.py`.
4. FastAPI device scopes and revocation.
5. Android persistent Keystore identity, tunnel codec, local proxies, service.
6. UI: Windows P2P card, phone Internet screen, QR/paste pairing, approval dialog.
7. Optional WSS signaling helper with reconnect.
8. Hardening, PyInstaller `collect_all("aiortc")` / `collect_all("av")`,
   real-network tests, and `docs/P2P-REMOTE-TEST-REPORT.md`.

## Commands

```
cd "C:\Users\devar\Desktop\MAYA AI PROJECT"
git status
git diff

cd JARVIS
& "C:\Users\devar\Desktop\MAYA AI PROJECT\WINDOWS APPLICATION\windows\.venv\Scripts\python.exe" -m pytest custom/tests/test_p2p.py -q
```

## Rules for you

- Inspect before editing. Small changes. Run tests after every change.
- Do not fake results. If something is impossible, explain why.
- Report: files changed, tests run, results, next step.
- Start with verification only. Then begin Phase 1.

---
