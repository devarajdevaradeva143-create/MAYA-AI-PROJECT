# custom

Maya AI-oda **namma code ellam** inga irukkum.
`JARVIS/OpenJarvis/` = official engine — **read-only** ❌ (edit pannaadhu).

## Enna inga irukku?

```
custom/
├─ cli.py          ← `maya` command (click CLI)
├─ config.py       ← settings.yaml loader
├─ engine/         ← engine bridge (Lemonade HTTP / openjarvis subprocess)
│  └─ bridge.py    ← chat + health + streaming, strips <think> blocks
├─ persona/        ← persona load logic (girlfriend / english teacher)
├─ tools/          ← assistant, monitor, devices, knowledge, language...
│  ├─ assistant.py    ← reminders + to-dos (local JSON persistence)
│  ├─ chat_history.py ← chat history → memory/offline only
│  ├─ knowledge.py    ← PDF / text search + persisted index
│  ├─ language.py     ← Tanglish/Tamil/English detection, translation, transliteration
│  ├─ lipi_detect.py  ← optional offline Tanglish classifier (lipi-lid, 9.5 MB)
│  ├─ rag.py          ← chunking + BM25/semantic hybrid retrieval + grounded answers
│  ├─ embeddings.py   ← model2vec local embeddings (optional, BM25 fallback)
│  ├─ biometrics.py   ← Windows Hello face + Vosk phrase/voiceprint (local only)
│  ├─ devices.py      ← trusted pairing + HMAC-signed bundles (local only)
│  ├─ cloud.py        ← Gemini REST client (separate `maya-cloud` command)
│  ├─ monitor.py      ← CPU / RAM / GPU / NPU / temp / battery + alerts
│  ├─ habits.py       ← offline habit streaks
│  ├─ birthdays.py    ← birthday reminders + briefing integration
│  ├─ clipboard.py    ← permission-gated clipboard + snapshot history
│  ├─ shortcuts.py    ← offline keyboard shortcut reference
│  ├─ disk_analyzer.py ← read-only large-file / folder totals
│  ├─ battery_saver.py ← battery report, tips, power-plan switch
│  ├─ network_monitor.py ← local network rates + optional speed test
│  ├─ file_organizer.py ← dry-run organizer with undo log
│  ├─ weather.py      ← Open-Meteo weather (permission first)
│  ├─ notifications.py ← local Windows notification summary (WinRT)
│  ├─ emergency.py    ← local emergency contacts + alert card/sound/toast
│  ├─ password_vault.py ← encrypted local password vault
│  ├─ clipboard_autoclear.py ← detached vault clipboard auto-clear helper
│  ├─ security.py     ← PIN lock (PBKDF2), lockout, backup code
│  ├─ watchdog.py     ← idle/session auto-lock + optional voice re-check
│  ├─ voice.py        ← TTS (Piper → Windows SAPI), wake phrase
│  ├─ voice_stt.py    ← offline Vosk STT (file + microphone)
│  ├─ voice_clap.py   ← 3-clap wake detection
│  ├─ ocr.py          ← built-in Windows OCR (read text from images, offline)
│  ├─ browser_control.py ← web open/search/fetch + form fill (Playwright-core Node driver)
│  └─ store.py        ← offline JSON store helper
├─ tools/browser_driver/ ← `npm install` deps (playwright-core) + driver.js
├─ plugins/        ← future OpenJarvis plugins
├─ wheels/         ← offline wheels (vosk, comtypes, ...)
├─ tests/          ← pytest tests
└─ README.md
```

## Rule

| ✅ | ❌ |
|---|---|
| Namma code `custom/` la mattum | `JARVIS/OpenJarvis/` edit pannaadhu |
| Engine change venum-na `JARVIS/patches/*.patch` | Engine-la direct-ah code ezhuthaadhu |

## Epdi run pannanum?

Package install pannina `maya` command kidaikkum:

```powershell
cd JARVIS
uv run maya --help
uv run maya wake
uv run maya todo add "Review AGENTS.md"
uv run maya todo list
uv run maya todo complete 1
uv run maya reminder set "09:00" "Drink water"
uv run maya reminder list
uv run maya config
uv run maya chat                   # real AI chat (Lemonade engine)
uv run maya security set-pin 1234
uv run maya security unlock --face
uv run maya lock
uv run maya security watchdog          # idle/session auto-lock + optional voice check
uv run maya biometrics status
uv run maya monitor status
uv run maya voice speak "Hello da"
uv run maya knowledge search "keyword"
uv run maya knowledge rag-search "session lock"
uv run maya devices pair phone
uv run maya devices list
uv run maya devices export phone --source "..\docs" --out "D:\maya\bundle.json"
uv run maya devices import "D:\maya\bundle.json" --dest "D:\MayaInbox"
uv run maya ocr languages            # installed Windows OCR languages
uv run maya ocr read "C:\path\image.png" [--lang en-US] [--json]
uv run maya web fill "https://example.com/form" --field "Name=Deva" --field "Email=deva@example.com" --submit
uv run maya web fill "https://example.com/form" --field "Name=Deva" --keep-open
uv run maya habit add "Drink water"
uv run maya habit list
uv run maya habit done "Drink water"
uv run maya birthday add Amma 1970-01-01 --note Home
uv run maya birthday upcoming --days 30
uv run maya clipboard list
uv run maya shortcuts search screenshot
uv run maya monitor bigfiles "C:\Users\devar\Downloads" --min-mb 100
uv run maya battery status
uv run maya monitor network --sample 2
uv run maya organize plan "C:\Users\devar\Downloads"
uv run maya weather --city Chennai --days 2
uv run maya notifications summary
uv run maya emergency contact add Amma 12345 --note Home
uv run maya emergency alert --message "Need help" --no-sound --no-notify
uv run maya vault init
uv run maya vault add GitHub --username devar --generate
uv run maya vault list
uv run maya vault get GitHub --copy
uv run maya vault get GitHub --copy --clear-after 15
uv run maya vault hello enable
```

Clipboard read/write/copy, weather, speed test, emergency alerts and vault clipboard copy ask permission first (prompts show targets/field names, never secret values). Vault master passwords are always prompted hidden and never stored; `vault get --show` is the only command that prints an entry password. `vault get` auto-clears the clipboard after 30 seconds by default (`--clear-after N`, `--no-clear`), only when the clipboard still holds the copied password; the detached helper receives the secret via stdin, never via process args. Opt-in `vault hello enable` requires a Windows Hello face check before `vault get` reveals or copies a password (`vault hello status/disable`; master password is still required and nothing is stored for Hello).

`web fill` uses the local Node driver in `custom/tools/browser_driver/` (`playwright-core` + installed Edge/Chrome). Fresh clone-la ondhu thadava:

```powershell
npm install --prefix custom/tools/browser_driver
```

Cloud is a separate command (never mixed with offline memory):

```powershell
uv run maya-cloud status
uv run maya-cloud set-key
uv run maya-cloud ask "Explain CMake in two lines" --dry-run
```

Install illama, direct-ah:

```powershell
python -m custom.cli --help
python -m custom.cli todo list
```

Tests:

```powershell
uv run python -m pytest custom/tests -q
```

> Python 3.13 use pannu (`JARVIS/.python-version`). OpenJarvis engine
> `requires-python = ">=3.10,<3.14"` — so rendu-me 3.13 interpreter share pannum.

## Config

Ellam `MAYA AI/config/settings.yaml` la irundhu dhaan varum.
Code-la settings hardcode pannaadhu.

## Privacy 🔒

- To-dos / reminders → `MAYA AI/memory/offline/assistant.json` mattum
- Habits / birthdays / clipboard snapshots / organizer undo log / emergency contacts / vault → local offline stores (tests isolate with `MAYA_HABITS_STORE`, `MAYA_BIRTHDAYS_STORE`, `MAYA_CLIPBOARD_STORE`, `MAYA_ORGANIZER_STORE`, `MAYA_EMERGENCY_STORE`, `MAYA_VAULT_STORE`)
- Vault disk-la PBKDF2-HMAC-SHA256 (480k) + AES-256-GCM encrypted envelope mattum irukum; master password save pannaadhu; entry password explicit `vault get --show` illama print aagaadhu; copied password clipboard-la 30s default auto-clear aagum (`--clear-after`/`--no-clear`); optional `vault hello enable` Windows Hello reveal gate
- Weather (Open-Meteo) sends only the city name after permission; speed test downloads ~5 MB from speed.cloudflare.com after permission; notifications stay local/read-only; emergency mode never sends SMS/calls
- `memory/online/` kku ethuvum pogaadhu
- Personal details cloud-kku pogaadhu
- OpenJarvis read-only — namma ellam `custom/` la mattum ✅
