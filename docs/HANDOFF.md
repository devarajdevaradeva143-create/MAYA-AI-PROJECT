# HANDOFF PROMPT — Maya AI (copy everything below to another AI)

You are a senior Python engineer continuing **Maya AI**, a local-first personal
assistant for Windows (AMD Ryzen AI 5 340, Radeon 840M, Ryzen AI NPU).
All 13 build phases are done, plus the engine-backend selector, phone remote
(P2P) and World Explorer. Your job is the remaining work listed at the bottom.

---

## 1. HARD RULES (never break)

1. `JARVIS/OpenJarvis/` is **read-only**. Never edit it. Before you finish,
   `git -C JARVIS/OpenJarvis status --porcelain` must print nothing.
2. All our code lives in `JARVIS/custom/`. Engine changes would go to
   `JARVIS/patches/*.patch` (none exist yet).
3. Config comes only from `MAYA AI/config/settings.yaml` — never hardcode
   paths, model names, or thresholds.
4. Privacy: offline memory never goes to the internet; `memory/offline` and
   `memory/online` are never mixed; biometrics stay local; `DEVARAJ/` personal
   details are never uploaded.
5. Destructive or important actions need explicit user permission.
6. Maya is command-only — it must not act on its own.

---

## 2. ENVIRONMENT (verified working)

- Project root: `C:\Users\devar\Projectes\MAYA AI PROJECT`
- App venv: `JARVIS/.venv` — **Python 3.13.18**
- Engine venv: `JARVIS/.venv-engine` (`jarvis.exe`, OpenJarvis pinned via
  `uv sync --frozen` — do not regenerate `uv.lock`)
- Inference: **AMD Lemonade Server** on `http://localhost:13305`.
- Default model `Qwen3.5-2B-GGUF` (`llamacpp:vulkan`, GPU). NPU profile:
  `engine.npu_model: qwen3.5-2b-FLM`. CPU/NPU backends show as `installable`
  right now; `maya engine status` is the source of truth.
- Voice: `piper-tts` + `faster-whisper` + `vosk` are installed in
  `JARVIS/.venv` (Tamil TTS **and** Tamil STT work offline). Keep
  `av>=18,<19` — PyAV 19 breaks faster-whisper (`metadata_errors`).
- Endpoints: `GET /v1/models`, `GET /api/v1/health`,
  `POST /v1/chat/completions` (OpenAI-compatible).

> **Interpreter pitfall:** a bare `python` on this machine may resolve to
> **Python 3.14** (no httpx / project deps). Always use
> `JARVIS\.venv\Scripts\python.exe` or `uv run` from `JARVIS/`.

---

## 3. RUN AND VERIFY

```powershell
cd "C:\Users\devar\Projectes\MAYA AI PROJECT\JARVIS"
$py = ".venv\Scripts\python.exe"

& $py -m custom.cli --help
& $py -m custom.cli chat                 # real LLM chat
& $py -m custom.cli monitor status
& $py -m custom.cli security status
& $py -m custom.cli biometrics status
& $py -m custom.cli security watchdog --help
& $py -m custom.cli voice status
& $py -m custom.cli voice speak "Vanakkam da" --lang tamil
& $py -m custom.cli engine status
& $py -m custom.cli doctor
& $py -m custom.cli briefing
& $py -m custom.cli expense summary
& $py -m custom.cli audit tail
& $py -m custom.cli logs tail
& $py -m custom.cli knowledge rag-index "..\docs"
& $py -m custom.cli knowledge rag-search "session lock"
& $py -m custom.cli devices list

& $py -m pytest custom/tests -q          # 560 passed, 1 skipped (~2.5 min)
& $py -m pytest custom/tests -q -k "not live"   # quick pass
& $py -m pytest custom/tests --collect-only -q  # just the count
git -C OpenJarvis status --porcelain     # must be empty
```

Windows launcher: `MAYA AI\scripts\maya.ps1 <args>`

---

## 4. ARCHITECTURE (what already exists)

```
JARVIS/custom/
├─ cli.py             click CLI, all commands, LockedGroup guard
├─ cloud_cli.py       separate `maya-cloud` command, LockedCloudGroup guard
├─ config.py          settings.yaml loader (PROJECT_ROOT aware)
├─ engine/bridge.py   Lemonade HTTP + openjarvis subprocess modes,
│                     health/list_models/chat/chat_stream, strips  thinking
├─ engine/backend_manager.py  locator for `MAYA AI/Engine` (CPU/GPU/NPU)
├─ persona/loader.py  girlfriend + english-teacher personas
├─ tools/
│  ├─ store.py        atomic local JSON store
│  ├─ assistant.py    todos, reminders, daily schedule, reminder scheduler
│  ├─ chat_history.py chat log → memory/offline only
│  ├─ knowledge.py    pdf/txt/md indexing + keyword content search
│  ├─ rag.py          chunking + BM25/semantic hybrid retrieval + grounded answers
│  ├─ embeddings.py   model2vec local embeddings (optional, BM25 fallback)
│  ├─ monitor.py      CPU/RAM/GPU/NPU/temp/battery/SSD + threshold alerts + loop
│  ├─ security.py     PIN (PBKDF2), lockout, backup code, session lock, alerts
│  ├─ watchdog.py     idle/session auto-lock + optional voice re-check
│  ├─ biometrics.py   Windows Hello face + Vosk phrase/voiceprint (local only)
│  ├─ voice.py        Piper TTS + faster-whisper STT, SAPI fallback, wake phrase
│  ├─ voice_stt.py    offline Vosk STT (file + microphone) + 48 kHz capture
│  ├─ kuyil_tts.py    optional Kuyil Tanglish TTS (needs the `kuyil` extra)
│  ├─ voice_clap.py   3-clap wake detection
│  ├─ cloud.py        Gemini REST client, key from .env, confirmation
│  ├─ devices.py      trusted pairing + HMAC-signed bundles; discovery/ADB/wifi
│  ├─ audit.py        append-only JSONL audit trail (secrets redacted)
│  ├─ jsonlog.py      structured app log → memory/offline/logs/maya.jsonl
│  ├─ doctor.py       read-only install health checks (`maya doctor`)
│  ├─ briefing.py     daily briefing (todos/reminders/system/alerts)
│  └─ expenses.py     offline expense tracker (add/list/summary)
│  └─ language.py     language detection helpers (translations still stubs)
├─ plugins/           extension point (empty)
└─ tests/             561 tests (560 pass, 1 skip)
```

Eval harness (repo root): `evals/run.py` + `evals/tamil_tanglish.jsonl` —
12 Tamil/Tanglish cases, keyword scoring, writes `evals/report.md`. Baseline
2026-12-04: 7/12 (58%).

`MAYA AI/Engine/` (loaded via `sys.path`, not a normal import):
- `manager.py` resolve → load → verify → fallback; `hardware.py` CPU/GPU/NPU
  detection; `lemonade.py` CLI + HTTP; `backends/{cpu,gpu,npu}/backend.py`
  profiles. Exposed as `maya engine status | use | bench`.

OS layer:
- `WINDOWS APPLICATION/windows/app/maya_tray.py` — tray app (needs `pystray` + `pillow`;
  falls back to terminal chat when missing)
- `WINDOWS APPLICATION/windows/app/install_autostart.ps1` — Task Scheduler autostart
- `MAYA AI/scripts/maya.ps1` — launcher (verified on Windows)

Docs: `docs/ROADMAP.md` (phase status), `docs/ENGINE-SETUP.md`,
`docs/KNOWLEDGE.md`, `docs/VOICE.md`, `docs/CLOUD.md`,
`docs/BIOMETRICS.md`, `docs/DEVICES.md`, `docs/HANDOFF.md` (this file).

---

## 5. DONE — DO NOT REDO

Phases 1–13: foundation/tests · OpenJarvis install + bridge · Lemonade NPU
model selection · real chat + persona + offline history · monitor/knowledge/
assistant hardening · PIN security · voice (English SAPI TTS, Vosk STT,
clap wake) · OS layer + docs · cloud (`maya-cloud`) · hybrid RAG · face +
voice biometrics + full session lock guard · trusted device pairing + signed
sync bundles · session watchdog (idle/session auto-lock + optional voice
re-check).

Later work (after Phase 13): **engine backend selector**
(`maya engine status/use/bench`, GPU verified, fallback to `Qwen3.5-2B-GGUF`),
**phone remote / P2P** over LAN + internet (`fc7032e`, 61 P2P tests),
**World Explorer** (`84a743c` + Cesium fix `a12852f`), **Tamil voice**
(Piper `ta_IN-rasa_female` TTS + faster-whisper `small` STT, verified
round-trip), **built-in Windows OCR** (`maya ocr read/languages`),
**browser form fill** (`maya web fill` via Playwright-core Node driver +
installed Edge/Chrome), and **Section 21 extra features** (2026-12-19): habits,
birthdays + briefing, clipboard manager/history, shortcut catalog, disk
bigfile/folder analyzer, battery saver, local network monitor + permission-gated
speed test, smart file organizer with undo, weather (Open-Meteo, permission
first), notification summary (WinRT listener; verified `Allowed` here),
emergency mode (local card + optional sound/toast, no SMS/calls), and encrypted
local password vault (PBKDF2-HMAC-SHA256 480k + AES-256-GCM, hidden master
prompt, clipboard auto-clear default 30s, opt-in Windows Hello reveal gate).

Verified: real model reply through the bridge (GPU ready today), `maya chat`
produces answers, PIN set/unlock/change flows correct, English + Tamil
STT/TTS and hybrid RAG tested end to end, biometrics live-tested (same
voice 1.000, different voice 0.228 rejected), locked CLI and `maya-cloud`
blocked, device pairing/bundle tamper tests green, watchdog live-tested
(auto-locked after idle and recorded an alert), `OpenJarvis` git clean.

Current test inventory: `JARVIS/custom/tests` — **804 collected, 803 passed,
0 failed, 1 skipped** (~4.1 min on 2026-12-20; includes 13 new Section 21 test
modules). `test_cloud.py` isolates from local `settings.yaml` (`_cloud_cfg`
mock) and explicitly covers `cloud.enabled: false`; `test_habits.py` uses
today's date dynamically. P2P WebRTC tests need the optional `aiortc` package
(installed in `JARVIS/.venv`); without it 5 of them fail instead of skipping.
Windows app: 309 tests. Android: 72 JVM tests.

Hardening pass (2026-12-04): RAG prompt-injection guard (sanitise + wrap
context), append-only audit log with secret redaction, confirmation-gate
regression tests, `maya doctor`, structured JSONL logs, daily briefing and an
offline expense tracker. `python evals/run.py` records Tamil/Tanglish quality
(baseline 7/12).

Device security audit (0 Critical, 0 High, 5 Medium, 7 Low) completed; all
Medium findings are fixed: 128-bit generated / 16+ char human codes with
whitespace stripping, no code-derived public id in bundles, junction/symlink
containment, staged import with backup/rollback and duplicate/prefix path
pre-validation, and limits enforced before reads/decodes. Hardening also
covers Windows ADS/reserved names/control chars, KDF algorithm+iteration
validation, terminal-escape sanitising, owner-only store/bundle permissions,
corrupt-store preservation, sensitive-file deny-list and `--ask-code`.

---

## 6. PENDING WORK — DO IN THIS ORDER

1. **P2P real-network matrix** (parked — needs the user's phone)
   Code is done and the P2P tests pass (`fc7032e`); the 10 manual scenarios in
   `docs/P2P-REMOTE-TEST-REPORT.md` §11 have not been run on two independent
   networks. Automated tests do not prove real-internet traversal.
   Related: phone-remote token rotation + rate limiting are still missing.

2. **Tamil/Tanglish quality — measured, still weak**
   `evals/` now exists: `python evals/run.py` sends 12 Tamil/Tanglish cases to
   the local engine and writes `evals/report.md` + `evals/last_run.json`.
   **Baseline (2026-12-04): 7/12 (58%), avg 4.1 s.** Real failures: Tamil
   arithmetic, self-introduction, Tanglish follow-through, vowel listing.
   Next: a `tamil-lm-2b` router / IndicConformer STT (design only), or a
   stronger model for Tamil turns. Re-run the harness after any change and
   compare against 7/12 — do not claim improvement without it.
   Optional: `minishlab/potion-multilingual-128M` embeddings (≈512 MB) for
   better Tamil retrieval via `knowledge.embedding_model`, then re-index.

3. **Language Intelligence quality**
   `tools/language.py` does detection, translation (local engine + dictionary
   fallback) and transliteration. Quality is bounded by the 2B model; the eval
   harness is the way to show any change. Treat it as best-effort.

4. **Extra features - done**
   Section 21 extras are implemented (2026-12-19): habits, birthdays + briefing,
   clipboard manager/history, shortcut catalog, disk big-file/folder analyzer,
   battery saver, local network monitor + permission-gated speed test, smart
   file organizer with undo, weather (Open-Meteo, permission first),
   notification summary (WinRT listener, verified `Allowed` here), emergency
   mode (local card + optional sound/toast, no SMS/calls), and encrypted local
   password vault (PBKDF2-HMAC-SHA256 480k + AES-256-GCM, hidden master prompt,
   clipboard auto-clear default 30s, opt-in Windows Hello reveal gate).
   OCR (`maya ocr read/languages`) and browser form fill remain done. See
   `docs/STATUS.md` for verification counts and `docs/PENDING.md` for remaining
   decisions (emergency SMS/calls, weather default city, clipboard history
   encryption).

5. **Release**
   A signed release APK (`MOBILE APPLICATION/`) still needs a keystore and
   password from the user. Debug builds are fine.

Done since the old list (do not redo): Tamil TTS + STT, Windows tray, mobile
app phases 0–12, engine backends, legacy script cleanup, RAG prompt-injection
guard, audit log, confirm-gate tests, `maya doctor`, structured JSON logs,
daily briefing, expense tracker, eval harness + baseline.

---

## 7. KNOWN ISSUES / PITFALLS

- Every Qwen FLM model is **weak in Tamil/Tanglish**. The 8B model is stronger
  but slow (~45 s) and emits ` thinking` blocks; the bridge strips them.
  Change `engine.model` in `settings.yaml`, never in code.
- PowerShell reports `Exit code: 1` for `uv`/`jarvis` even on success because
  they log warnings to stderr. Harmless.
- `openjarvis.security: Failed to set up rate limiter: No module named
  'openjarvis_rust'` is a harmless warning.
- Tests must isolate storage with temporary paths:
  `MAYA_ASSISTANT_STORE`, `MAYA_SECURITY_STORE`, `MAYA_BIOMETRICS_STORE`,
  `MAYA_CHAT_HISTORY`, `MAYA_KNOWLEDGE_INDEX`, `MAYA_RAG_INDEX`,
  `MAYA_DEVICES_STORE`, `MAYA_ENV_FILE`, plus Section 21 stores:
  `MAYA_HABITS_STORE`, `MAYA_BIRTHDAYS_STORE`, `MAYA_CLIPBOARD_STORE`,
  `MAYA_ORGANIZER_STORE`, `MAYA_EMERGENCY_STORE`, `MAYA_VAULT_STORE`.
  Never let tests write into `MAYA AI/memory/offline/`.
- The real security store **exists** (`MAYA AI/memory/offline/security.json`),
  so the session lock/guard is active. Tests must never point at it.
- PyAV must stay `<19` (`av>=18,<19`): faster-whisper 1.2.1 calls
  `av.open(metadata_errors=...)` and PyAV 19 removed it.
- `voice.tts.engine` is `auto`: Tamil → Piper `ta_IN-rasa_female`, English →
  Piper `en_US-amy`, SAPI only as fallback. Kuyil still needs the `kuyil`
  extra (torch) and is skipped when absent.
- `security` is both a click group and the manager singleton in `cli.py`; it is
  imported as `security_manager`. Keep that alias.
- Lock guard: `LockedGroup` allows `security`, `biometrics`, `lock`, `version`
  plus all `--help`; `LockedCloudGroup` allows `status` / `--help`. Blocked
  commands exit 1 and do not create alerts.
- `cli.py` needs `if __name__ == "__main__": main()` at the end or
  `python -m custom.cli` prints nothing.
- Importing `custom.cli` eagerly in `custom/__init__.py` triggers a
  `RuntimeWarning`; the lazy `__getattr__` must stay.
- Device bundles are **signed, not encrypted**. Never describe them as
  encrypted, and never bundle `DEVARAJ/` for an untrusted destination.
- Bundles have **no anti-replay/nonce**: re-importing an old signed bundle with
  `--overwrite` restores old contents. Documented in `docs/DEVICES.md`; do not
  claim rollback protection.
- Pairing codes are long-lived shared secrets: never pass them on the command
  line in examples (shell history), and never log or print them after pairing.
- `security watchdog` is **command-only**; never add it to autostart without
  the user asking. Idle lock needs `GetLastInputInfo` (Windows); on Wayland it reports idle locking inactive.
- Voice re-check is periodic and **fail-closed** once enabled: no signal, a
  mismatch or a mic error locks the session. It is skipped (not failed) when
  no voice password is enrolled or the speaker model is missing.

---

## 8. HOW TO WORK

1. Read `AGENTS.md` and `JARVIS/AGENTS.md` before touching anything.
2. Small steps: one feature, then run pytest, then move on.
3. Never edit `OpenJarvis`; check its git status before you report done.
4. Say clearly what is implemented and what is still a stub — no invented
   capabilities.

**First action:** run the verification commands in section 3, report the
current state, then ask the user which pending item to start.
