# Maya AI — Windows Desktop App

Local-first PySide6 desktop app in `WINDOWS APPLICATION\windows\`.

## UI — QML (Qt Quick) shell

The default desktop shell is **QML (Qt Quick)** while the Python backend stays
unchanged:

- `app/qml/main.qml` — application window, glass backdrop, sidebar navigation
  (`bridge.navItems`), larger Maya profile photo (default bundled asset or a
  custom DP picked in Settings → Appearance → Maya DP), header
  clock/status/theme button, page `Loader`
  (only the active page is instantiated), toast host and `LockOverlay`.
- `app/qml/components/` — `GlassCard`, `Icon` (glyph provider), `MButton`,
  `MTextField`, `MToggle`, `Pill`, `SectionTitle`, `ToggleRow`, `SettingField`,
  `SettingToggle`, `SettingChoice`, `LockOverlay`.
- `app/qml/pages/` — Chat, Voice, Monitor (System Monitor v2.5 dashboard with
  CPU / RAM / Storage / GPU / NPU / Network cards + 60 s line chart), Phone
  Remote, Teacher, Security, Settings — all wired to the same services as the
  widgets pages.
- `app/ui/qml_bridge.py` — `QmlBridge` exposes services as Qt properties/slots;
  blocking calls run on daemon threads and report through Qt signals. Theme
  colors come from `palette_for(mode)` (`app/ui/theme.py`), glyphs render via
  `MayaGlyphProvider` (`paint_glyph`), QR/screen frames via image providers.
- `app/ui/qml_app.py` — `create_qml_app()` sets up `QQuickStyle("Basic")`,
  registers providers/context properties and loads `main.qml`.
- `app/main.py` uses QML by default; `--classic-ui` or `MAYA_UI=classic`
  selects the classic widgets shell, and a QML load failure falls back to
  widgets automatically. `mayaai.spec` bundles `app/qml` plus the PySide6
  QtQuick/QtQuickControls2 modules.

## UI — neon glass (classic widgets: Voice + Chat + Monitoring)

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
- **Monitoring page (QML default + classic --classic-ui)**: follows the System
  Monitor v2.5 layout in the blue-neon glass family — "SYSTEM MONITOR v2.5 //
  <host>" title strip, hardware summary band (host / CPU / RAM / GPU / NPU with
  TOPS / active adapter), six live stat cards (CPU / RAM / Storage / GPU / NPU /
  Network) with per-metric accents, a unified 60-second performance chart with
  inline legend values, a disks panel and a status footer (health, power,
  uptime, poll rate 2 s). Real telemetry only: CPU/RAM/Storage/Network come from
  psutil + `custom.tools.monitor`; GPU % comes from the Windows GPU counter; NPU
  % comes from the driver counter when exposed and otherwise renders `—` with
  the detected NPU name + TOPS and "usage N/A" (never an invented number);
  network Mbps is diffed between polls (first poll shows `—`). Paired phones
  appear in a box only when phone stats exist; each phone gets full-size
  CPU / Battery / Storage / RAM / Uptime tiles, a CPU / Battery / RAM /
  Storage legend and its own neon 60-second graph (from
  `phone_devices[].history` or the local 60 s samples), and shows "Waiting for
  phone telemetry…" when no fresh samples exist. In the QML dashboard laptop telemetry comes first (title +
  hardware band, live stat cards, 60-second chart, disks) and the paired-phone
  box sits second, right below disks. The page scrolls with a styled cyan
  scrollbar; the phone box is fully visible after scrolling down.
- **Settings page**: follows the mobile app's Settings format — grouped
  rounded cards of action rows (accent icon tile + title + subtitle + chevron)
  where every home row has its own mobile-style icon tile and each detail
  header repeats its category icon; choice settings (theme, hardware, TTS
  engine, permissions) render as selectable option cards with icon tiles,
  descriptions and a radio dot; and the "Maya AI · Private by design" tagline;
  search, unsaved-changes chip, bottom action bar and all existing controls
  stay wired to `SettingsRepository`.
  Appearance → **Maya DP** lets you choose a PNG/JPG/WebP photo: it is
  centre-cropped, circle-masked to 512×512 and saved under `<data_root>/avatar`,
  with `ui.avatar_path` in `settings.yaml` (empty = bundled photo); the
  sidebar and QML chat avatar use it immediately and Reset removes the copy.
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
.\.venv\Scripts\python.exe -m pytest -q      # 470 tests (469 pass, 1 skipped without native build)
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
