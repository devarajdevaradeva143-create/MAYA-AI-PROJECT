# MAYA Project - Pending List

Updated: 2026-12-20

## In Progress

- (none)

## Pending - Needs Decisions / Info

- [ ] YouTube control method: browser automation, YouTube API, or media keys?
- [ ] Phone connection method: Phone Link, Bluetooth, or USB?
- [ ] Laptop and phone OS details (for OS-control commands)
- [ ] Emergency real SMS/calls: needs the phone connection method above. Current emergency mode is local only (card + optional `winsound` alarm + local Windows toast); nothing is sent automatically.
- [ ] Weather default city: pass `--city` per call, or add `weather.city: "Your City"` to `MAYA AI/config/settings.yaml` (user-edited config; not hardcoded).
- [ ] Optional follow-ups: encrypted vs plaintext clipboard history, and notification-listener access on other PCs (Windows Settings > Privacy & security > Notifications).

## Pending - OS / Device Commands (not implemented)

- [ ] Connect laptop to phone
- [ ] Pair Bluetooth earbuds (adapter on/off is done)

## Deferred

- [ ] System prompt / persona review by Deva ("system prompt la latera pathukalam")

## Done

- [x] Browser form fill via Playwright: `maya web fill <url> --field "Label=value" ...`
  - `--click`, `--submit`, `--screenshot`, `--keep-open`, `--headless`,
    `--wait-ms`, `--timeout-ms`, `--browser auto|edge|chrome|chromium`,
    `--profile-dir` for persistent logins.
  - Fields match by label, placeholder, name/id, ARIA label or selector
    (`css=`/`xpath=`/`name=`/`id=`/`label=`/`placeholder=`/`text=`/`role=`).
    Handles text inputs, textarea, select, checkbox/radio, file; permission
    prompt shows field names only (never values); visible browser by default.
  - Node driver `JARVIS/custom/tools/browser_driver/` uses `playwright-core`
    (npm) + installed Edge/Chrome; no Python dependency. After a fresh clone:
    `npm install --prefix JARVIS/custom/tools/browser_driver` (no browser
    download needed when Edge/Chrome is installed).
  - Tests: `JARVIS/custom/tests/test_browser_control.py` (19 tests incl.
    real headless Edge form fill + submit; `node_modules` is gitignored)
- [x] OCR: `maya ocr read <image> [--lang en-US]` / `maya ocr languages`
  - Built-in Windows OCR (`Windows.Media.Ocr` via Windows PowerShell), offline,
    no tesseract/Python dependency. Reads PNG/JPEG/BMP/TIFF/GIF; large images
    downscaled to the OCR limit automatically. Clear error when the language
    pack is missing (available languages listed).
  - On this laptop OCR languages: `en-GB`, `en-US` (Tamil needs the Windows
    Tamil OCR language feature installed).
  - Tests: `JARVIS/custom/tests/test_ocr.py` (16 tests incl. a real Windows OCR render test)
- [x] MAYA 3.0.0 merged GGUF on NPU: converted to FLM q4nx (474 tensors, 2.562 GiB),
  registered FLM tag `maya:4b` -> Lemonade `maya-4b-FLM`, `flm check` passes,
  `settings.yaml` points to it; pendrive read-only.
- [x] YouTube: `maya youtube open / search / play / pause / seek / close`
  - seek = focus the YouTube window + arrow keys (±5s per press); close asks permission
- [x] Personal check-in: `maya checkin add / list / summary` (offline JSON)
- [x] Focus mode: `maya focus start / status / stop / stats` (timer survives restarts)
- [x] Radio control: `maya radios status / wifi / bluetooth / airplane / location on|off`
  - Wi-Fi, Bluetooth adapter, airplane mode (admin venum), location (per-user)
  - Honest error when Windows needs administrator rights
- [x] Media control: `maya media play / pause / next / prev / stop / mute` (standard media keys, any player)
- [x] PC cleanup: `maya cleanup scan / delete` (allowlisted cache folders, 24h+ old files, list + confirm before delete)
- [x] Hardware details: `maya monitor hardware`
- [x] Storage details: `maya monitor storage`
- [x] Chrome open/search: `maya web open <url>`, `maya web search <query>`, `maya web fetch <url>`
- [x] System Monitoring
  - CPU / GPU / NPU usage, RAM, temperature, battery, network, SSD health
  - `maya monitor status / alerts / thresholds / start`; chat-la background loop
  - Windows temperature + SSD health via PowerShell/CIM, GPU usage via GPU Engine counters
  - Thresholds + interval + alert cooldown configurable in `settings.yaml` (`monitor:` section)
  - All-drive disk check, SSD health and network-down alerts, alert cooldown (5 min)
  - Tests: `JARVIS/custom/tests/test_monitor.py`
- [x] Persona updated: Maya, Deva's classmate and girlfriend (human persona)
- [x] 10k Tanglish dataset built and validated (removed 2026-12-07)
- [x] Dataset uploaded to Kaggle (removed 2026-12-07)
- [x] Training pipeline, local data, Kaggle dataset + kernels removed (2026-12-07)
- [x] Kaggle CLI installed and authenticated (OAuth, user `dev2370`)
- [x] Section 21 extra features (2026-12-19), local/offline except explicitly permission-gated online calls:
  - Habits: `maya habit add/list/done/undo/stats/remove` (`MAYA_HABITS_STORE`)
  - Birthdays: `maya birthday add/list/upcoming/remove` + daily briefing section (`MAYA_BIRTHDAYS_STORE`)
  - Clipboard manager: `maya clipboard read/save/list/show/copy/delete/clear` (explicit snapshots only; permission-gated real clipboard; `MAYA_CLIPBOARD_STORE`)
  - Shortcut helper: `maya shortcuts list/search/categories/show` (offline static catalog)
  - Disk analyzer: `maya monitor bigfiles [PATH] [--min-mb] [--top] [--folders] [--json]` (read-only)
  - Battery saver: `maya battery status/tips/saver on|off` (status/tips local; power-plan switch confirms first via `powercfg`)
  - Network monitor: `maya monitor network [--sample] [--speedtest] [--json]` (local rates/totals; optional speed test is permission-gated, downloads ~5 MB from speed.cloudflare.com)
  - Smart organizer: `maya organize plan/apply/undo/last` (dry-run first, never overwrites, undo log in `MAYA_ORGANIZER_STORE`)
  - Weather: `maya weather [--city] [--days 1-3] [--json]` (Open-Meteo, permission first; only city name sent)
  - Notification summary: `maya notifications status/summary` (local WinRT `UserNotificationListener`; spike verified access `Allowed` on this PC, 0 notifications at probe time; never sends/persists)
  - Emergency mode: `maya emergency contact add/list/remove`, `maya emergency alert [--message] [--no-sound] [--no-notify]` (local card + optional sound/toast behind permission; no SMS/calls; `MAYA_EMERGENCY_STORE`)
  - Password vault: `maya vault init/add/list/get/remove/change-password` (PBKDF2-HMAC-SHA256 480k + AES-256-GCM envelope; hidden master prompt; default `get` copies to permission-gated clipboard, `--show` explicit; clipboard auto-clear after 30s by default via detached helper, `--clear-after N`/`--no-clear`, clears only if clipboard still matches; secret passed via stdin, never process args; opt-in Windows Hello reveal gate via `vault hello enable/disable/status`, checked before `get` shows/copies, master password still required, flag stored inside AEAD envelope; `MAYA_VAULT_STORE`)
  - Tests: 13 new test modules + briefing integration (targeted 164 passed); full suite 803 passed, 0 failed, 1 skipped (804 collected); ruff clean. `test_cloud.py` now isolates from local `settings.yaml` (`_cloud_cfg` mock) so `cloud.enabled: false` no longer causes failures, and explicitly covers the disabled path; `test_habits.py` uses today's date dynamically. Manual CLI smoke passed with temp/env-override stores (vault hidden-prompt CLI/Hello/auto-clear covered by isolated tests + core API smoke and detached helper spawn check).
