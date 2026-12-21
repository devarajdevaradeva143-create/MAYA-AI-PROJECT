# Maya AI - Project Status

> **Single source of truth for the current state.**
> Verified: 2026-12-05 on HP OmniBook 5 (Ryzen AI 5 340, Radeon 840M, 13.8 GB RAM);
> OCR + browser fill + Section 21 extra features + docs updated 2026-12-20.
> NPU model verified: 2026-12-09 (custom `maya-4b-FLM`, FLM tag `maya:4b`)
>
> Historical docs (`HANDOFF.md`, `IMPROVEMENT-PLAN.md`, `ROADMAP.md`, `*-PLAN.md`,
> test reports) are kept for reference and may be out of date.

## What Maya is

Local-first personal assistant for Windows (CLI + desktop app + Android phone
remote). Persona: Maya, Deva's classmate and girlfriend - Tanglish in Roman
script, no Tamil Unicode, no emoji.

## Verified today

- Core test suite: `803 passed, 1 skipped` (0 failed, 804 collected) on 2026-12-20
  (Section 21 extra features add 13 new test modules + briefing integration;
  `test_cloud.py` now isolates from local `settings.yaml` so the runtime
  `cloud.enabled: false` no longer causes failures, and covers the disabled
  path explicitly; OCR (16) and browser (19) suites still pass, incl. real
  headless Edge form fill/submit). With cloud enabled the older suite was
  `608 passed, 1 skipped` on 2026-12-05.
- Windows desktop app suite: `361 passed` on 2026-12-20, including 6 new
  Settings UX tests (two-pane nav, live search, unsaved-changes chip, semantic
  status tones, dark/light QSS coverage). Settings page redesigned as a
  two-pane glass workspace.
- Ruff: clean on `JARVIS/custom` + `MAYA INTELLIGENCE`
- Real-hardware checks: `monitor hardware`, `monitor storage`, `radios status`,
  `cleanup scan` (425.6 MB reclaimable), `checkin`, `focus`, `web fetch`,
  `ocr languages` (`en-GB, en-US`) and `ocr read` on a rendered PNG (2026-12-19)
- Section 21 smoke (2026-12-19, temp/env-override stores): habits, birthdays,
  clipboard history list/clear, shortcuts, monitor bigfiles, battery status/tips,
  monitor network, organizer plan/apply/last/undo, weather no-city error,
  notifications status/summary (WinRT listener access `Allowed`, 0 notifications
  at probe time), emergency contacts/alert card, and vault core API
  encrypt/decrypt/change-password, detached clipboard auto-clear helper spawn
  (no clipboard change when text did not match) and `MAYA.exe --face-check`
  (`AVAILABILITY=Available`). Vault hidden-prompt CLI and opt-in Windows Hello
  gate are covered by isolated mocked tests (no real Hello prompt); no SMS/calls
  and no real stores/clipboard changes were touched.
- Custom NPU model: `E:\MAYA-3.0.0\maya-4b-Q4_K_M.gguf` (read-only) converted to
  FLM q4nx, registered as `maya:4b` -> Lemonade `maya-4b-FLM`; `flm check` passes,
  EngineManager loads it on NPU (ctx 8192), Tanglish replies verified. Pendrive untouched.
- `JARVIS/OpenJarvis` untouched

## How to run

```powershell
cd "C:\Users\devar\Projectes\MAYA AI PROJECT\JARVIS"
$py = ".venv\Scripts\python.exe"
& $py -m custom.cli --help
& $py -m custom.cli chat
& $py -m custom.cli monitor status
& $py -m custom.cli doctor
```

Task runner from the project root:

```powershell
.\scripts\dev.ps1 test          # core tests
.\scripts\dev.ps1 test-windows  # Windows app tests
.\scripts\dev.ps1 test-android  # Android unit tests
.\scripts\dev.ps1 lint
.\scripts\dev.ps1 doctor
```

## Capability map

| Area | Status |
|---|---|
| Chat + persona (local engine) | working - NPU `maya-4b-FLM` (MAYA 3.0.0 merged weights) |
| Voice (TTS / STT / clap wake) | working in `JARVIS/.venv` (Tamil TTS + STT) |
| System monitoring + alerts | CPU / GPU / NPU / RAM / temp / battery / network / SSD, threshold loop with cooldown |
| Extra: habits / birthdays | `maya habit ...`, `maya birthday ...`; upcoming birthdays appear in daily briefing (offline) |
| Extra: clipboard / shortcuts | `maya clipboard ...` explicit snapshots + permission-gated clipboard; `maya shortcuts ...` offline catalog |
| Extra: disk / battery / network | `maya monitor bigfiles` (read-only), `maya battery status/tips/saver`, `maya monitor network` (optional permission-gated speed test) |
| Extra: organizer | `maya organize plan/apply/undo/last` - dry-run, conflict-safe, undo log |
| Extra: weather / notifications | `maya weather` Open-Meteo permission-first; `maya notifications status/summary` local WinRT listener |
| Extra: emergency / vault | `maya emergency contact ...` + `alert` (local only, no SMS/calls); `maya vault ...` PBKDF2 480k + AES-256-GCM local vault, hidden master prompt, copied passwords auto-clear from clipboard after 30s by default, optional Windows Hello reveal gate (`vault hello enable`) |
| Cleanup | `maya cleanup scan/delete` - allowlisted caches, 24h+ files, list + confirm |
| Media / YouTube | `maya media ...`, `maya youtube open/search/play/pause/seek/close` |
| Radios | `maya radios status/wifi/bluetooth/airplane/location` (admin rights for some) |
| Check-in / focus | `maya checkin add/list/summary`, `maya focus start/status/stop/stats` |
| Memory UX | `maya memory list/show/edit/delete/forget/clear/export/import` (AES-GCM export) |
| Browser | `maya web open/search/fetch`; `maya web fill` fills forms/clicks/submits via Playwright-core Node driver + installed Edge/Chrome (permission first, no values logged) |
| OCR | `maya ocr read <image> [--lang]` / `maya ocr languages` - built-in Windows OCR (offline; installed language packs, here `en-GB`/`en-US`) |
| Phone remote / P2P | implemented + token auth tests; real-network matrix pending (needs phone) |
| Windows app Settings page | two-pane glass workspace: left nav + search, card sections, sticky save bar, unsaved-changes chip, semantic status lines, dark/light QSS (2026-12-20) |
| 4B LoRA training | removed 2026-12-07 (local data, Kaggle dataset + kernels deleted) |

## Known pending

See `docs/PENDING.md` for the live list.

## Rules (short)

- `JARVIS/OpenJarvis/` is read-only; our code lives in `JARVIS/custom/`.
- Config single source: `MAYA AI/config/settings.yaml`.
- Offline memory never goes online; destructive actions need explicit permission.
