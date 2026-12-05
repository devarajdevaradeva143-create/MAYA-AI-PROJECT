# Engine Backends Implementation Plan

- Date: 2026-12-03
- Scope: make `MAYA AI/Engine/backends/{cpu,gpu,npu}` real, selectable inference backends
- Runtime: local Lemonade server (`http://localhost:13305`), no cloud fallback
- Status: **implemented** (Phases 0–4) — this file is kept as the design record.
  Live behaviour is documented in `docs/ENGINE-BACKENDS.md`; current machine
  state is reported by `maya engine status`.

## 0. Implementation outcome (2026-12-04)

All planned pieces exist and are wired:

- `MAYA AI/Engine/` — `manager.py`, `hardware.py`, `lemonade.py`, `models.py`,
  `backends/{cpu,gpu,npu}/backend.py`, `README.md`
- `JARVIS/custom/engine/backend_manager.py` — locator (`MAYA_ENGINE_ROOT`,
  PyInstaller `_MEIPASS`, project/source root) + manager proxy
- `custom/engine/bridge.py` — `health()`/`chat()` go through the manager when
  `engine.backend_control: true`; direct HTTP otherwise
- CLI — `maya engine status | use <auto|cpu|gpu|npu> | bench`
- Settings — `engine.hardware`, `engine.backend_control`, `engine.model`,
  `engine.npu_model`, `engine.health_cache_seconds`
- Tests — `JARVIS/custom/tests/test_engine.py` (fake CLI/HTTP: selection,
  missing backend/model, busy, verification, fallback, no auto-download)
- Lemonade `models_dir`/`extra_models_dir` point at the current project path
  (old Desktop path fixed in Phase 0)

Today's live status on this laptop (`maya engine status`): requested `auto` →
selected **gpu**, `Qwen3.5-2B-GGUF`, `ready: true`, backend `b11393`. NPU and
CPU currently report `installable` (they were installed and probe-verified
earlier — see `docs/ENGINE-BACKENDS.md`); switch back with
`lemonade backends install llamacpp:cpu` / `flm:npu` if needed.

## 1. What exists today

| Item | Current state |
|---|---|
| `MAYA AI/Engine/backends/cpu` | Empty placeholder (`.gitkeep`) |
| `MAYA AI/Engine/backends/gpu` | Empty placeholder (`.gitkeep`) |
| `MAYA AI/Engine/backends/npu` | Empty placeholder (`.gitkeep`) |
| `MAYA AI/Engine/config` | Empty placeholder (`.gitkeep`) |
| `settings.yaml` → `hardware` | `auto`, but **no code reads it** |
| Inference | `JARVIS/custom/engine/bridge.py` calls Lemonade over HTTP |
| Lemonade version | `2026.43.3` |
| Installed backends | `llamacpp:vulkan` (GPU), `flm:npu` (NPU) |
| Installable backends | `llamacpp:cpu`, `ryzenai-llm:npu` |
| Current loaded model | `Qwen3.5-2B-GGUF`, device `gpu`, recipe `llamacpp` |
| GPU | AMD Radeon 840M (Ryzen AI 5 340) |
| NPU | Ryzen AI, FLM v1.0.7 available |

Two real problems found while planning:

1. Lemonade's `models_dir` and `extra_models_dir` still point to
   `C:\Users\devar\Desktop\MAYA AI PROJECT\MAYA AI\Model` (old path). The
   project is now at `C:\Users\devar\Projectes\MAYA AI PROJECT`.
2. `engine.hardware` is a dead setting. Nothing selects or verifies a backend.

## 2. Goal

One command/setting chooses CPU, GPU, or NPU; the app loads the right model
with the right Lemonade recipe, verifies it is ready, and reports a clear error
when a backend or model is missing.

Non-goals for this phase:

- Do not write a new inference runtime; Lemonade stays the runtime.
- Do not auto-download multi-GB models or auto-install backends.
- Do not add cloud/TURN/relay fallback.
- Do not edit `JARVIS/OpenJarvis/`.
- Do not change LAN/remote/P2P behavior.

## 3. Architecture

```
JARVIS/custom/engine/
  bridge.py                  # existing HTTP client; calls manager lazily
  backend_manager.py         # locator + thin bridge to MAYA AI/Engine
  backends/                  # optional Python adapters if package missing
        (none in v1)

MAYA AI/Engine/
  __init__.py                # public exports
  hardware.py                # CPU/GPU/NPU detection
  manager.py                 # resolve -> load -> verify -> fallback
  lemonade.py                # CLI + HTTP helpers (no hardcoded paths)
  models.py                  # profile/status dataclasses
  config/
    hardware.json            # optional per-machine overrides only
  backends/
    __init__.py
    base.py                  # BackendProfile protocol
    cpu/backend.py           # llamacpp + cpu profile
    gpu/backend.py           # llamacpp + vulkan profile
    npu/backend.py           # flm + npu profile
```

`MAYA AI/Engine` is loaded exactly like `MAYA INTELLIGENCE`:
`JARVIS/custom/engine/backend_manager.py` finds the package root, inserts it on
`sys.path`, then imports `Engine.manager`. PyInstaller bundles the folder as
`Engine` (or under `MAYA AI/Engine`) and the locator checks `_MEIPASS` first.

## 4. Backend profiles

| Backend | Recipe | Device | Default model | Backend state | Notes |
|---|---|---|---|---|---|
| `cpu` | `llamacpp` | `cpu` | `Qwen3.5-2B-GGUF` | installable | Same GGUF as GPU; slowest, always available after install |
| `gpu` | `llamacpp` | `vulkan` | `Qwen3.5-2B-GGUF` | installed | Current verified path; Radeon 840M |
| `npu` | `flm` | `npu` | `qwen3.5-2b-FLM` | installed (FLM) | 3.1 GB model not downloaded yet |

The same model family (Qwen3.5 2B) is available for all three paths, so replies
stay consistent when switching.

Load commands the manager will use:

```powershell
# GPU (current)
lemonade load Qwen3.5-2B-GGUF --llamacpp vulkan --ctx-size 4096

# CPU (after: lemonade backends install llamacpp:cpu)
lemonade load Qwen3.5-2B-GGUF --llamacpp cpu --ctx-size 4096

# NPU (after: lemonade pull qwen3.5-2b-FLM)
lemonade load qwen3.5-2b-FLM --ctx-size 4096

# Always unload the previous model first (max_loaded_models = 1)
lemonade unload
```

## 5. Selection and fallback policy

`settings.yaml` stays the source of truth:

```yaml
engine:
  hardware: auto        # auto | cpu | gpu | npu
  backend_control: true # false = old behaviour, direct HTTP only
  model: Qwen3.5-2B-GGUF
```

Resolution order:

1. Explicit `cpu` / `gpu` / `npu`: use it or fail with a clear code.
2. `auto`: GPU if installed, then NPU if installed and model present, then CPU.
3. If the selected backend's model is missing: return `model_missing` with the
   exact `lemonade pull` command; never download silently.
4. If the selected backend is missing: return `backend_missing` with the exact
   `lemonade backends install` command; never install silently.
5. If loading fails: one local fallback step (NPU → GPU → CPU), log the reason,
   and report `fallback_from` in status. No cloud fallback.

A single lock prevents two chats from switching models at once. If Lemonade
reports `is_busy` or `is_streaming`, return `engine_busy` instead of unloading.

## 6. Verification after load

The manager reads `/api/v1/health` and checks:

- `status == "ok"`
- `all_models_loaded[0].model_name` matches the requested model
- `device` matches `cpu` / `gpu` / `npu`
- `recipe` matches `llamacpp` / `flm`
- `backend_health == "ready"`

Then it sends one tiny chat request (`max_tokens: 8`) to prove generation works.
This check runs only on load/switch or after a health-cache expiry (30 s), not on
every message.

## 7. Integration points

### `JARVIS/custom/engine/bridge.py`

- Add lazy `backend_manager`; import only when `engine.backend_control` is true.
- `health()` returns the existing fields plus `hardware`, `backend`, `device`,
  `recipe`, `model`, `ready`, `fallback_from`.
- `chat()` calls `ensure_ready()` once per cache window; on a connection error it
  retries once after re-checking the backend.
- If the Engine package is missing, keep today's direct HTTP behavior.

### CLI

Add a small `maya engine` group:

```text
maya engine status              # detected hardware, selected backend, ready
maya engine use gpu             # writes hardware, unloads/loads, verifies
maya engine use auto
maya engine bench [--backend]   # optional tokens/s + first-token latency
```

### Windows Settings

Add an "AI Engine" block:

- Requested hardware selector (`auto` / `cpu` / `gpu` / `npu`)
- Detected devices and backend install state
- Current model/device/recipe and ready/error
- "Apply & Load" button with confirmation before unload
- Install/pull hints with size; no silent downloads

### Server health

`GET /api/v1/health` adds optional fields (additive, no breaking change):
`hardware`, `backend`, `device`, `recipe`, `engine_model`, `engine_ready`.

## 8. Phase plan

### Phase 0 — fix the environment (0.5 day)

- Update Lemonade `models_dir` / `extra_models_dir` to the current project path
  with `lemonade config set` (explicit, logged).
- Document the commands; do not edit Lemonade files by hand.
- Acceptance: `lemonade status` launch command points inside
  `C:\Users\devar\Projectes\MAYA AI PROJECT`, current GPU model still replies.

### Phase 1 — package + detection (1 day)

- Create `MAYA AI/Engine` package, `models.py`, `hardware.py`, `lemonade.py`,
  `config/hardware.json`.
- Create `cpu/`, `gpu/`, `npu/backend.py` profiles.
- Add `custom/engine/backend_manager.py` locator.
- Tests: parse the current `lemonade backends --all` output; detection is
  read-only; missing CLI gives `engine_unavailable`; no hardcoded project paths.
- Acceptance: `maya engine status` (or a Python one-liner) prints
  CPU/GPU/NPU availability and the resolved profile without loading anything.

### Phase 2 — manager + bridge integration (1.5 days)

- Implement `ensure_ready()`, `switch()`, unload/load, health verification,
  fallback, lock, and error codes.
- Wire `EngineBridge.health/chat` behind `backend_control`.
- Add `maya engine use`.
- Tests with fake CLI/HTTP: explicit backend, auto priority, missing backend,
  missing model, busy engine, fallback, load verification, no auto-download.
- Acceptance: forcing `gpu` reloads the current model and chat works; forcing
  `npu` before the model exists returns `model_missing` with the exact command.

### Phase 3 — UI + status (1 day)

- Settings block + Apply & Load.
- Health endpoint fields.
- CLI status table.
- Tests: settings write path, status rendering, error messages.
- Acceptance: switch GPU → CPU (after install) from the UI without restarting
  the app; a failed switch leaves the previous model usable.

### Phase 4 — real backend validation + packaging (1 day)

- Install `llamacpp:cpu` and benchmark CPU vs GPU.
- With owner approval, pull `qwen3.5-2b-FLM` (3.1 GB) and benchmark NPU.
- Record first-token latency, tokens/s, memory, and reply quality.
- Add `Engine` to `mayaai.spec` datas; verify the frozen app locates it.
- Update `MAYA AI/Engine/README.md`, `docs/ENGINE-BACKENDS.md`,
  `docs/ENGINE-BENCHMARKS.md`.
- Acceptance: all three backends pass a tiny chat on this laptop; frozen exe
  reports the same status; existing tests stay green.

## 9. Test matrix

| Area | Test |
|---|---|
| Backend table parsing | Current machine snapshot: vulkan + flm installed, cpu + ryzenai installable |
| Auto selection | GPU first, NPU second, CPU last; explicit override wins |
| Missing backend | `backend_missing` + install command, no download |
| Missing model | `model_missing` + pull command, no download |
| Busy engine | No unload while `is_busy` / `is_streaming` |
| Load verification | Wrong device/recipe/model fails the switch |
| Fallback | NPU load failure falls back to GPU once, reports reason |
| No regressions | Existing `test_engine.py`, Windows suite, Android/P2P unaffected |
| Live GPU | Load current model, tiny chat, unload/reload |
| Live CPU | After `llamacpp:cpu` install |
| Live NPU | Opt-in after `qwen3.5-2b-FLM` pull |
| Packaging | Frozen exe imports `Engine` and reports status |

## 10. Risks

1. **Lemonade CLI drift.** Version `2026.43.3` is parsed from text tables. Pin
   the tested version in docs and fail gracefully if the table changes.
2. **NPU model size.** `qwen3.5-2b-FLM` is 3.1 GB; download needs explicit
   approval and disk space.
3. **CPU backend not installed.** First use needs
   `lemonade backends install llamacpp:cpu`.
4. **ROCm is not the default.** Radeon 840M (`gfx1152`) support varies; Vulkan
   is the verified GPU path. Do not switch to ROCm without a benchmark.
5. **Model switch latency.** `max_loaded_models = 1` means unload + load; avoid
   switching during an active stream.
6. **Stale Lemonade paths.** Must fix Phase 0 or models load from the old
   Desktop folder.
7. **Package import.** `MAYA AI` contains a space; use the
   `intelligence_bridge.py` locator pattern, not a normal package import.
8. **PyInstaller.** The Engine folder must be added to datas; otherwise the
   frozen app silently falls back to direct HTTP.

## 11. Decisions needed

1. Code location: `MAYA AI/Engine` package + `custom` locator (recommended), or
   all adapters directly in `JARVIS/custom/engine/backends`?
2. Auto priority: GPU → NPU → CPU (recommended, matches today), or NPU first?
3. NPU model: `qwen3.5-2b-FLM` (3.1 GB, same family — recommended) or a smaller
   `llama3.2-1b-FLM` (1.3 GB, different model)?
4. Allow `lemonade backends install llamacpp:cpu` automatically after a UI
   confirmation, or only print the command?
5. Should the manager start Lemonade if the server is down, or only report it?
   Recommended: report only in v1; server lifecycle stays separate.

## 12. Estimated effort

| Phase | Effort |
|---|---|
| Phase 0 | 0.5 day |
| Phase 1 | 1 day |
| Phase 2 | 1.5 days |
| Phase 3 | 1 day |
| Phase 4 | 1 day |
| **Total** | **~5 working days** |

The phases are ordered so each one is testable on its own. No phase touches
`JARVIS/OpenJarvis/`, and nothing is committed or pushed without approval.
