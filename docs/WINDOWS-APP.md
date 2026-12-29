# Maya AI — Windows Desktop App

Local-first PySide6 desktop app in `WINDOWS APPLICATION\windows\`.

## UI — neon glass (Voice + Chat + Monitoring)

The Voice and Chat screens and the shell follow the blue-neon glass mockups
(`58075.png`, `58031.png` at the repo root); the Monitoring page follows the
System Monitor v2.5 screenshot (`Downloads\image_912d0e51.jpg`) in the same
neon-glass family:

- **Shell**: navy-gradient sidebar with two-tone `MAYA AI` wordmark, cyan
  active pill, version-only footer; header carries a live clock, honest
  status chip and the settings gear.
- **Voice page**: immersive background inside a glowing neon frame, top
  header bar (Maya logo + `MAYA AI` brand + subtitle + Online/date/settings
  gear pill wired to the Settings page), animated waveform + glowing mic orb,
  "Try Saying" suggestion chips (route into chat via `suggested_prompt` →
  `ChatPage.prefill`), bottom control bar (Voice / Language / Volume / Mode)
  wired to real settings, collapsible "Voice setup" drawer keeps the
  transcript, wake and TTS controls.
- **Chat page**: neon frame + glass header (Maya avatar + brand + honest
  Online/Offline chip + Wi-Fi + live clock) over a compact persona/model/New
  chat row, blue-gradient user bubbles with initial avatar, timestamp and
  sent checks, glass assistant bubbles with Maya avatar and timestamps, pill
  composer with circular mic/image buttons and a circular send→stop button.
- **Monitoring page**: "SYSTEM MONITOR // <host>" header, hardware summary
  band, five live stat cards (CPU / RAM / Storage / GPU / Network) with
  per-metric neon accents (`MONITOR_*` tokens), a unified 60-second
  performance chart with filled series, inline legend chips and a live
  "Now" marker, and a status footer (health, power, uptime, poll rate, 2 s).
  Real telemetry only: GPU % comes from the Windows GPU counter, network
  Mbps is diffed between polls (first poll shows `—`), missing readings show
  an em dash. Paired phones appear in a panel only when phone stats exist;
  each phone gets compact Battery / Storage / RAM / Uptime cards plus its own
  neon 60-second graph (battery / RAM / storage, from `phone_devices[].history`)
  and shows "Waiting for phone telemetry…" when no fresh samples exist.
- **Settings page**: follows the mobile app's Settings format — grouped
  rounded cards of action rows (accent icon tile + title + subtitle + chevron),
  section cards with icon headers, mobile-style choice cards for the theme,
  and the "Maya AI · Private by design" tagline; search, unsaved-changes chip,
  bottom action bar and all existing controls stay wired to `SettingsRepository`.
- **Design system**: tokens in `app/ui/theme.py` (`NEON_*`, `MONITOR_*`,
  `SETTINGS_TILE_COLORS`, `neon_rgba()`) plus the QSS object names
  (`#glassPanel`, `#tryChip`, `#bubbleUserNeo`, `#composerBar`, `#monitorCard`,
  `#monitorChartPanel`, `#settingsNavGroup`, `#settingsChoiceRow`, …);
  reusable widgets in `app/ui/widgets/glass.py` (`WaveformWidget`,
  `WaveGlyph`, `MicOrbWidget`, `TrySayingCard`, `BackgroundWidget`,
  `ClockLabel`, `MayaAvatar`, `WifiBadge`, `OrbBadge`, `GlassPanel`);
  monitor widgets (`StatCard`,
  `UnifiedChartWidget`, `ElidedLabel`) live in `monitor_page.py`.
- **Background photo**: drop `bg_maya.png` into `app/ui/assets/` (see its
  README) and the Voice/Chat/Monitoring pages load it; until then a painted
  navy gradient with bokeh fallback is used. The assets folder is bundled by
  `mayaai.spec`.

## Features

- Chat: streaming, Stop, Retry, persona switch (Maya / English Teacher), history
- Voice: STT (Vosk), TTS (SAPI), 3-clap wake, "Maya Maya Maya" name wake
- PC control: 15 actions with confirm dialog for risky ones
- Monitoring: CPU, RAM, GPU, NPU, battery, disks, uptime (live cards)
- English Teacher: vocabulary, grammar, pronunciation, idioms
- Security: PIN (PBKDF2, local store), Windows Hello, voiceprint, lock screen
- Hybrid native core: Rust `maya_core.exe` sidecar (PIN PBKDF2-SHA256,
  SHA-256, HMAC-SHA256, OS random) + C++ `maya_native.dll` (mic DSP pipeline,
  peak, RMS, voiced frames), Python fallback if absent/failed
- Cloud AI (optional): Gemini fallback in chat (`Send to Gemini`), key in `.env`
- Settings: YAML + timestamped backups, theme, tray behaviour, phone server,
  **Hybrid native core** card (status badges, versions, self-test, refresh)
- Phone server: Start/Stop/PIN from Settings; headless mode (`--headless`)
- Phone server auto-start: optional "Start phone server with Maya" checkbox
  in Settings (persisted as `server.auto_start`; runs in a worker thread)
- Tray: close-to-tray, minimize-to-tray, start-minimized (`--tray`)

## Hybrid native core (Rust + C++)

The app is a 3-language hybrid; Python keeps the UI, AI orchestration and
phone server, and delegates the hot/tricky spots to two native modules:

- **Rust** (`WINDOWS APPLICATION\windows\native\rust\maya_core`, zero crates):
  persistent stdin/stdout sidecar `maya_core.exe` behind
  `JARVIS\custom\tools\native_bridge.py`. Handles PIN hashing
  (`_salted_hash` → PBKDF2-HMAC-SHA256 200k iterations, identical digests to
  hashlib), SHA-256, HMAC-SHA256 and OS random bytes. One process is kept
  alive and reused; it restarts once if it exits.
- **C++** (`WINDOWS APPLICATION\windows\native\cpp\maya_native`): plain-C ABI
  DLL `maya_native.dll` loaded via `ctypes`. Runs the full microphone pipeline
  (`_prepare_for_vosk`: 7.2 kHz low-pass → 16 kHz linear resample → 120 Hz
  high-pass → peak normalise 0.8) plus peak/RMS/20 ms voiced-frame helpers,
  matching the Python reference within ≤ 2 LSB (in practice exact).
- **Fallback**: if a binary is missing, fails, or `MAYA_DISABLE_NATIVE=1` is
  set, the Python implementation runs transparently. `native_status()` and
  `run_self_test()` report per-backend state; the Settings → General →
  **Hybrid native core** card shows `Active` / `Python fallback` / `Disabled`
  badges with versions, plus **Run self-test** and **Refresh** buttons.
- **Startup**: `app/main.py` logs `Hybrid native core: ...` and supports
  `--native-status` for a CLI readout.
- **Build**: `native\build_native.ps1` builds both binaries into `native\bin\`
  (gitignored) and `mayaai.spec` bundles them into `_internal\native\`. See
  `WINDOWS APPLICATION\windows\native\README.md` for the protocol, ABI and
  toolchain notes.

## Maya Desktop (Tauri 2 + React) — preview UI

`WINDOWS APPLICATION\maya-desktop\` is the upgraded desktop shell approved
after the hybrid core work: **Tauri 2** (Rust) + **React 19** + **TypeScript**
+ **Vite** + **Tailwind CSS v4**. The PySide6 app in `windows\` is untouched
and keeps working in parallel.

### Architecture

```
maya-desktop (Tauri window, tray, single exe)
  └─ React/TS/Tailwind webview (7 pages, neon-glass dark/light tokens)
        │  fetch 127.0.0.1:<random>  (Authorization: Bearer <token>)
        ▼
  app.bridge_server (FastAPI sidecar, 127.0.0.1 only)
        └─ reuses existing windows/app/services/* + JARVIS/custom/tools/*
              └─ Rust maya_core.exe + C++ maya_native.dll (Python fallback)
```

- **Shell (`maya-desktop\src-tauri`)** — spawns
  `<windows>\.venv\Scripts\python.exe -m app.bridge_server --port 0 --parent-pid <pid>`
  with `CREATE_NO_WINDOW`, reads `MAYA_BRIDGE_READY <port> <token>` from
  stdout, and returns port + token to the frontend via the `bridge_status`
  command. Python resolution order: `MAYA_PYTHON` → `<windows>\.venv\Scripts\python.exe`
  → `python` on `PATH`. Windows folder discovery: `MAYA_WINDOWS_DIR` →
  `CARGO_MANIFEST_DIR\..\..\windows` (dev) → walking up from the exe
  (`windows\`, `resources\windows\`). Tray menu: Show Maya, New chat, Quick
  Ask, Settings, Quit; closing hides to tray unless `ui.close_to_tray` is off.
  The bridge also watches the shell PID and exits if it disappears.
- **Bridge (`windows\app\bridge_server.py`)** — FastAPI + uvicorn bound to
  `127.0.0.1` on a random port (`--port 0`). A random 48-hex-char token is
  generated unless `--token` is passed and printed in the ready line so it
  never appears in argv. `/health` is open; every `/api/*` call requires
  `Authorization: Bearer <token>` or `X-Maya-Token`. CORS is open so the Vite
  dev server can connect. `--parent-pid` enables the watchdog.
- **Frontend (`maya-desktop\src`)** — pages: Chat, Voice, Monitoring, Phone
  Remote, English Teacher, Security, Settings. Extras: command palette
  (`Ctrl+K`), Quick Ask overlay (`Ctrl+Shift+Space` or tray), slash commands in
  chat (`/help /clear /new /voice /lock /theme /settings /persona /export`),
  SSE streaming with stop/retry, live telemetry polling, toast notifications,
  and theme persistence through `ui.theme`.

### Bridge endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Open liveness probe (`service: maya-bridge`) |
| GET | `/api/health` | Bridge + app version details |
| GET/POST | `/api/settings` | Read / update whitelisted keys (validated, backed up) |
| GET/POST | `/api/chat` | History + persona / streaming chat (SSE `chunk`/`done`/`error`) |
| POST | `/api/chat/cancel`, `/api/chat/new`, `/api/chat/persona` | Stop stream, reset, switch persona |
| GET/POST | `/api/native/status`, `/api/native/selftest`, `/api/native/reset` | Hybrid core status / self-test / reload |
| GET | `/api/monitor` | Live CPU/RAM/GPU/NPU/battery/disk/network + top processes |
| GET/POST | `/api/voice/status`, `/api/voice/listen`, `/api/voice/speak`, `/api/voice/stop` | Local STT / TTS controls |
| GET/POST | `/api/phone/status`, `/api/phone/start`, `/api/phone/stop`, `/api/phone/pin`, `/api/phone/qr` | LAN phone pairing server |
| GET/POST | `/api/security/status`, `/api/security/lock`, `/api/security/unlock`, `/api/security/set-pin` | PIN lock, alerts, biometric availability |
| GET | `/api/teacher` | Daily word, grammar, pronunciation, idioms, progress |
| GET | `/api/diagnostics` | Version, platform, paths, native status, log tail |

### Run and test

```powershell
# 1. Standalone bridge (for browser preview or manual API checks)
cd "WINDOWS APPLICATION\windows"
.\.venv\Scripts\python.exe -m app.bridge_server --port 8765 --token dev-token
.\.venv\Scripts\python.exe -m pytest tests\test_bridge_server.py -q   # 9 tests

# 2. Tauri dev (Rust shell + Vite dev server)
cd "WINDOWS APPLICATION\maya-desktop"
npm install
npm run tauri dev

# 3. Frontend checks / tests / release exe (no installer bundle)
npm run build           # tsc --noEmit && vite build
npm test                # Vitest + Testing Library (41 tests)
$env:PATH = "C:\Users\devar\windres_wrap;C:\Users\devar\w64devkit\w64devkit\bin;$env:USERPROFILE\.cargo\bin;$env:PATH"
npx tauri build --no-bundle   # -> src-tauri\target\release\maya-desktop.exe
```

Browser preview against a manually started bridge: run `npm run dev`, open
`http://127.0.0.1:5173`, then in DevTools set
`window.__MAYA_BRIDGE__ = { baseUrl: 'http://127.0.0.1:8765', token: 'dev-token' }`
and reload (or set `VITE_MAYA_BRIDGE_URL` / `VITE_MAYA_BRIDGE_TOKEN` in
`maya-desktop\.env.local`). Use `MAYA_PYTHON` and `MAYA_WINDOWS_DIR` to point
the Tauri shell at a different Python or `windows\` folder. The desktop exe is
unsigned and built with the GNU toolchain (`x86_64-pc-windows-gnu`, w64devkit
linker); Tauri crate versions are pinned to the cached 2.12.x line
(`tauri = "=2.12.1"`, `tauri-build = "=2.7.1"`, `@tauri-apps/api` 2.12.0).

### Security boundary

- The bridge binds only `127.0.0.1` and requires the per-launch bearer token
  printed on stdout; the token is never passed in argv or baked into the
  frontend bundle.
- Settings writes stay whitelisted and validated by the existing
  `SettingsRepository`; API keys and cloud secrets are never returned to the
  UI.
- Native core status, self-test, security lock/unlock and phone pairing reuse
  the existing Python services, so behaviour matches the PySide6 app.

## Run

```powershell
cd "WINDOWS APPLICATION\windows"
.\.venv\Scripts\python.exe -m app                 # GUI
.\.venv\Scripts\python.exe -m app --tray          # start in tray
.\.venv\Scripts\python.exe -m app --headless      # phone server only
.\.venv\Scripts\python.exe -m app --native-status # Rust/C++ backend status
```

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest -q      # 417 tests (1 skipped without native build)
.\.venv\Scripts\ruff.exe check app tests      # clean
```

## Build

```powershell
.\.venv\Scripts\python.exe -m PyInstaller mayaai.spec --noconfirm
# -> dist\mayaai\mayaai.exe  (one-folder build)
```

The spec uses `COLLECT` (one-folder), not one-file: a 335 MB one-file exe
extracts itself to `%TEMP%` on every launch (~18 s). The folder build starts in
~2 s. Keep the whole `dist\mayaai\` folder together when moving/copying the app.

### Desktop shortcut

`C:\Users\devar\Desktop\Maya AI.lnk` →
`WINDOWS APPLICATION\windows\dist\mayaai\mayaai.exe`
(working dir `dist\mayaai`, icon from the exe).

### How the exe finds `MAYA AI\`

A packaged build must not use `__file__` (it lives in the PyInstaller temp
extraction folder). Resolution order, implemented in `app/paths.py` and
mirrored in `JARVIS\custom\config.py`:

1. `MAYA_AI_HOME` (validated against `config\settings.yaml`)
2. `MAYA AI\` beside the exe, then at each parent folder up to 5 levels
   (`dist\` → `windows\` → `WINDOWS APPLICATION\` → project root)
3. dev fallback: `WINDOWS APPLICATION\windows\..\..\MAYA AI`

At startup the app publishes the resolved folder as `MAYA_AI_HOME` so
`JARVIS\custom` (config, memory, voice, security) uses the same one.

## Security model

- PIN hashed with PBKDF2-SHA256 (200k iterations) + salt in
  `MAYA AI\memory\offline\security.json`. **Never** stored in `settings.yaml`.
- Windows Hello via the trusted `MAYA.exe` helper (local only).
- Voiceprint via Vosk x-vectors (centroid + cosine, threshold 0.65).
- Lock screen shown at startup when a PIN is set and the session is locked.

## AI Engine switches (Lemonade / Gemini)

Settings → **AI Engine** has two On/Off switches, so you can run either brain
or both:

- **Lemonade (local engine)** writes `engine.enabled`. Off means chat will not
  call the laptop model: every message goes straight to Gemini (no per-message
  prompt), as long as Gemini is on and a key is saved. If it is not, the Chat
  page asks you to turn one on in Settings.
- **Gemini (cloud AI)** writes `cloud.enabled`.

Each switch shows **On** (green) or **Off** (grey) and saves immediately, so
the open Chat page updates its engine badge without a restart. If both switches
are off the settings card says chat cannot answer. Every reply bubble is labelled
with who produced it — `Lemonade (local)` or `Gemini (cloud)` — and shows
"Thinking…" until the first chunk arrives.

## Cloud AI (Gemini) — opt-in

The desktop app is offline by default. Cloud is a fallback the user must ask
for, not a mode you switch on:

1. Settings → **AI Engine → Gemini**: paste an API key (from
   <https://aistudio.google.com/app/apikey>) and press **Save key**. It is
   written to `MAYA AI PROJECT\.env` as `GEMINI_API_KEY`, never printed.
2. Switching the local engine off is the standing confirmation: from then on
   each message is sent to Gemini without asking again. If the local engine is
   on but fails (offline, timeout), Gemini answers that message automatically —
   there is no per-message "Send to Gemini" click any more.
3. **Gemini prompt** — the box under the switch (writes `cloud.system_prompt`)
   is sent as Gemini's `systemInstruction` with every request; empty means
   Gemini's own default. Press **Save prompt** to store it.
4. Only the message you typed leaves the laptop — offline history, memory
   files and personal details are never attached.
5. `cloud.enabled: false` in `settings.yaml` (or the switch) makes every
   cloud call refuse. Cloud exchanges are logged separately in
   `MAYA AI\memory\online\cloud_log.jsonl`.

Code: `app/services/cloud_service.py` wraps `custom/tools/cloud.py`, the only
module that talks to the internet.

## Notes

- `pystray` + `pillow` are dependencies of `WINDOWS APPLICATION\windows` (not the JARVIS venv).
- `JARVIS\OpenJarvis\` is read-only.
- Detailed completion plan: `docs\WINDOWS-APP-COMPLETION-PLAN.md`.
