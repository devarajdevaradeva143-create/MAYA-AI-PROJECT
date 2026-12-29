# Laptop — Windows

Maya AI desktop app for Windows (PySide6, Python 3.13) — a 3-language hybrid
with a Rust security sidecar (`maya_core.exe`) and a C++ audio DLL
(`maya_native.dll`), both with automatic Python fallback.

- UI: PySide6 (Python 3.13)
- Engine: `JARVIS\custom` reuse
- Native cores: Rust PBKDF2/SHA-256/HMAC/random + C++ mic DSP (`native\`)
- Phone server: FastAPI `:8420`
- Tray + autostart + wake (3 clap / "Maya" x3)

## Full plan

```
WINDOWS APPLICATION\windows\PLAN.md
```

## Shared API

```
docs\API-CONTRACT.md
```

## Status

Build complete — all 7 pages wired (chat, voice, monitor, phone remote, teacher, security, settings). PC Control page removed from the UI; phone-server PC actions remain.
425 tests pass (1 skipped), ruff clean. One-folder build at `dist\mayaai\mayaai.exe`
(folder build = no per-launch `%TEMP%` extraction, opens in ~2 s instead of ~18 s)
with the native cores bundled in `_internal\native\`.

### Implemented
- Chat: streaming, Stop, Retry, persona switch, history persistence
- Voice: STT, TTS, clap wake, name wake, Voice page
- PC control: 15 actions + confirm dialog for risky ones
- Monitoring: CPU/RAM/GPU/NPU/battery/disks/uptime cards
- English Teacher: vocabulary, grammar, pronunciation, idioms
- Security: PIN (PBKDF2, local store), Windows Hello, voiceprint, lock screen
- Settings: YAML + backups, theme, tray behaviour, phone server control, plus
  the **Hybrid native core** card (backend status, versions, self-test, refresh)
- Native cores: Rust sidecar for PIN PBKDF2-SHA256 + hashes + OS random; C++
  mic DSP pipeline; `--native-status` CLI flag; `MAYA_DISABLE_NATIVE=1` forces
  pure Python
- Phone server: Start/Stop/PIN from Settings; headless mode
- Tray: close-to-tray, minimize-to-tray, start-minimized

### Run (packaged)

```
Desktop\Maya AI.lnk   ->   dist\mayaai\mayaai.exe
```

Point the shortcut at `dist\mayaai\mayaai.exe` (not the old `dist\mayaai.exe`,
which no longer exists). The exe locates `MAYA AI\` from its own folder (or
`MAYA_AI_HOME`), so the shortcut works without setting any environment
variable. See `docs\WINDOWS-APP.md` for the resolution order.

### Run

```powershell
cd "WINDOWS APPLICATION\windows"
.\.venv\Scripts\python.exe -m app                # GUI
.\.venv\Scripts\python.exe -m app --tray         # start in tray
.\.venv\Scripts\python.exe -m app --headless     # phone server only
.\.venv\Scripts\python.exe -m app --native-status # print Rust/C++ backend status
```

### Native cores (Rust + C++)

Sources live in `native\` (see `native\README.md`). Rebuild the binaries and
bundle them into the packaged app:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\native\build_native.ps1
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm mayaai.spec
```

Outputs (`native\bin\`, Rust `target\`) are gitignored. If the binaries are
absent or fail, every feature falls back to pure Python automatically; set
`MAYA_DISABLE_NATIVE=1` to force the fallback on purpose.

### Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check app tests
```

### Maya Desktop preview (Tauri 2 + React)

A second, native desktop shell lives beside the PySide app in
`WINDOWS APPLICATION\maya-desktop\`: **Tauri 2 (Rust) + React 19 + TypeScript +
Vite + Tailwind CSS v4**. It covers all 7 pages (Chat, Voice, Monitoring, Phone
Remote, English Teacher, Security, Settings), adds a command palette (`Ctrl+K`),
Quick Ask (`Ctrl+Shift+Space`), tray menu, live clock and dark/light themes,
and reuses the same Python services through a local bridge sidecar.

- **Bridge** — `python -m app.bridge_server --port 0 --parent-pid <pid>` in
  `app\bridge_server.py` (FastAPI). Binds `127.0.0.1` on a random port, prints
  `MAYA_BRIDGE_READY <port> <token>` on stdout, and requires
  `Authorization: Bearer <token>` (or `X-Maya-Token`) on every `/api/*` route;
  `/health` is open. It stops itself if the parent shell exits.
- **Shell** — `maya-desktop\src-tauri` spawns the bridge with the venv's
  `python.exe`, captures the port + token, exposes them to the webview through
  `bridge_status`, and owns the tray, close-to-tray and `navigate` events.
  Override discovery with `MAYA_PYTHON` / `MAYA_WINDOWS_DIR` when needed.
- **Frontend** — `maya-desktop\src` (React + Tailwind tokens mirroring the
  neon-glass palette), typed API client in `src\lib\bridge.ts`, SSE chat
  streaming, and Vitest + Testing Library tests.
- The existing PySide6 app stays unchanged and remains the packaged/default
  desktop app; both UIs can run side by side.

```powershell
# bridge only (browser preview, optional curl / tests)
cd "WINDOWS APPLICATION\windows"
.\.venv\Scripts\python.exe -m app.bridge_server --port 8765 --token dev-token

# Tauri dev shell + React dev server (Rust/GNU toolchain on PATH)
cd "WINDOWS APPLICATION\maya-desktop"
npm run tauri dev

# frontend checks / tests / production build
npm run build          # tsc --noEmit && vite build
npm test               # Vitest (41 tests)
npx tauri build --no-bundle   # -> src-tauri\target\release\maya-desktop.exe
```

See `docs\WINDOWS-APP.md` for the bridge endpoint list, browser-preview snippet
and packaging notes.

## Internet (WAN) remote — Tailscale

LAN/hotspot/USB control works today. For control over the Internet, use
**Tailscale** (recommended in `docs/WAN-REMOTE-DESIGN.md`). It gives the laptop a
stable private IP and WireGuard encryption with no relay to run.

1. Install Tailscale on the laptop and the phone; sign in to the same tailnet
   (<https://tailscale.com>).
2. Find the laptop's Tailscale IP (e.g. `100.x.y.z`).
3. Set it in `MAYA AI\config\settings.yaml`:
   ```yaml
   server:
     wan:
       enabled: true
       host: "100.x.y.z"     # advertised to the phone in /health
   ```
4. Start the phone server, then pair once over LAN. The phone can now use the
   Tailscale IP as the laptop host; all existing endpoints work unchanged.

The custom relay path (`relay_url` + TLS `cert_path`/`key_path`) is a skeleton:
no relay is deployed and WAN TLS ACME is not implemented. Keep `mode: lan` and
`enabled: false` unless you are running your own relay. `/health` reports
`capabilities: [..., "wan"]` and `wan_host` when WAN is enabled.

## Requirements / Modes (from `docs\REQUIREMENTS.md`)

Windows app must support (parity target):
- **AI MODE** — voice + text commands, open/close apps, file/folder creation, code write/run, file management, permission-gated actions.
- **REMOTE MODE** — live screen view, mouse + keyboard control, app open/close, file view/transfer, remote control over Wi-Fi/Hotspot/Internet, Bluetooth nearby device contact.
- **HYBRID MODE** — direct user control + AI autonomous work simultaneously; no control conflicts; user takeover on demand.

### Mode status (Windows)
- AI MODE: ✅ Partial (chat, voice, PC control, monitoring, teacher, security, settings).
- REMOTE MODE: ⚠️ Partial (phone server + screen share + PC actions).
- HYBRID MODE: ❌ Not started.
- Connection Manager: ⚠️ Partial (phone server). Shared module: `JARVIS\custom\tools\connection_manager.py`.
- Dual-boot awareness: ⚠️ Partial (server advertises OS).

## Existing files (keep)

- `app\maya_tray.py` — legacy tray (fallback)
- `app\install_autostart.ps1` — updated autostart
