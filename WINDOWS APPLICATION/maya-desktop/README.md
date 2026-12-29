# Maya AI Desktop (Tauri 2 + React)

Neon-glass desktop shell for Maya AI, built with **Tauri 2 (Rust) + React 19 +
TypeScript + Vite + Tailwind CSS v4**. It reuses the existing Python services
from `../windows` through a localhost-only FastAPI bridge sidecar, along with
the Rust `maya_core.exe` and C++ `maya_native.dll` cores (automatic Python
fallback stays intact). The PySide6 app in `../windows` keeps working in
parallel.

## Pages

| Page | What it does |
| --- | --- |
| Chat | Streaming replies, stop/retry, persona switch (Maya / English Teacher), markdown-lite, mic dictation, read aloud, copy/export, slash commands |
| Voice | STT/TTS engine status, one-shot listen and send to chat, speak text with stop, native audio pipeline status |
| Monitoring | Live CPU/RAM/GPU/network cards with sparklines, storage bars, battery/temp/uptime, top processes (2 s poll, pause/resume) |
| Phone Remote | LAN server start/stop, pairing PIN, QR code, paired devices |
| English Teacher | Daily word, grammar, pronunciation, idioms, conversation starters, progress stats |
| Security | PIN setup/change, lock/unlock, alerts, voiceprint/face availability, session details |
| Settings | Appearance/language/tray, AI engine, cloud fallback, phone server, voice, native cores + self-test, diagnostics |

Global extras: sidebar navigation, live header clock, hybrid core status pill,
theme toggle (dark / light / system), command palette (**Ctrl+K**), Quick Ask
overlay (**Ctrl+Shift+Space** or tray), tray menu (Show Maya, New chat, Quick
Ask, Settings, Quit), toasts, close-to-tray.

## How it works

```
React/Tailwind webview ──fetch + Bearer token──▶ FastAPI bridge (127.0.0.1:<random>)
                                                   └─ existing windows/app/services + JARVIS/custom tools
                                                        └─ Rust maya_core.exe + C++ maya_native.dll
```

- **Bridge** — `../windows/app/bridge_server.py`, started by the Rust shell as
  `<windows>\.venv\Scripts\python.exe -m app.bridge_server --port 0 --parent-pid <pid>`.
  It prints `MAYA_BRIDGE_READY <port> <token>` on stdout (token generated per
  launch, never in argv), requires `Authorization: Bearer <token>` or
  `X-Maya-Token` for `/api/*`, leaves `/health` open, and exits when the shell
  process disappears.
- **Rust shell** — `src-tauri/src/lib.rs`: spawns/drains the bridge, exposes
  `bridge_status`, `restart_bridge` and `set_close_to_tray` commands, emits
  `navigate` events for tray actions, owns the tray icon and close-to-tray
  behaviour, and kills the sidecar on exit.
- **Frontend** — `src/lib/bridge.ts` discovers the bridge (Tauri `invoke` →
  `window.__MAYA_BRIDGE__` → Vite env), handles typed API calls and the SSE
  chat stream. `src/lib/app-context.tsx` holds app-wide state.

## Development

```powershell
# Terminal 1 — start the Python bridge (not required for `tauri dev`, which spawns it)
cd ..\windows
.\.venv\Scripts\python.exe -m app.bridge_server --port 8765 --token dev-token

# Terminal 2 — Tauri dev shell + Vite dev server
cd ..\maya-desktop
npm install
npm run tauri dev
```

The Rust shell resolves the `windows` folder via `MAYA_WINDOWS_DIR`, then
`CARGO_MANIFEST_DIR\..\..\windows` (dev), then walking up from the exe
(packaged). Python resolves via `MAYA_PYTHON`, then
`<windows>\.venv\Scripts\python.exe`, then `python` on `PATH`.

### Browser-only preview

```powershell
npm run dev
# open http://127.0.0.1:5173 and run in DevTools:
# window.__MAYA_BRIDGE__ = { baseUrl: 'http://127.0.0.1:8765', token: 'dev-token' }
```

Alternatively set `VITE_MAYA_BRIDGE_URL` and `VITE_MAYA_BRIDGE_TOKEN` in
`.env.local`.

## Checks

```powershell
npm run build   # tsc --noEmit && vite build
npm test        # Vitest + Testing Library (41 tests)
```

## Release build

Requires the GNU Rust toolchain with the w64devkit linker plus the windres
wrapper (same setup as the Python app's `native\README.md`). Tauri crates are
pinned to `tauri = "=2.12.1"`, `tauri-build = "=2.7.1"` and `@tauri-apps/api`
`2.12.0` to match the cached registry.

```powershell
$env:PATH = "C:\Users\devar\windres_wrap;C:\Users\devar\w64devkit\w64devkit\bin;$env:USERPROFILE\.cargo\bin;$env:PATH"
npx tauri build --no-bundle
# -> src-tauri\target\release\maya-desktop.exe
```

Icons are generated from `scripts/make_icons.py` using the Windows venv
Pillow install; outputs live in `src-tauri/icons/`. Build outputs
(`node_modules/`, `dist/`, `src-tauri/target/`, `src-tauri/gen/`) are
gitignored.
