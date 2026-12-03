# Engine Backends — CPU / GPU / NPU

Status: implemented and verified on the local machine
(AMD Ryzen AI 5 340, Radeon 840M, Ryzen AI NPU).

## Verified results

| Backend | Recipe | Model | Result |
|---|---|---|---|
| GPU | `llamacpp:vulkan` (b11393) | `Qwen3.5-2B-GGUF` | ready, probe 0.28–0.61 s |
| NPU | `flm:npu` (v1.0.7) | `qwen3.5-2b-FLM` | ready, probe 0.71 s |
| CPU | `llamacpp:cpu` (b11393) | `Qwen3.5-2B-GGUF` | ready, probe 0.20 s |

Probes are the tiny "Reply with OK" request — they prove the backend loads
and generates, not throughput. Auto order: **GPU → NPU → CPU**.

## Architecture

```
JARVIS/custom/engine/bridge.py           chat + health (existing)
        │
        ├── backend_control=false  → direct HTTP to Lemonade (old path)
        └── backend_control=true   → custom/engine/backend_manager.py
                                      └── MAYA AI/Engine (imported via sys.path)
                                          ├── manager.py    EngineManager
                                          ├── lemonade.py   CLI + HTTP client
                                          ├── hardware.py   CPU/GPU/NPU detection
                                          └── backends/     cpu, gpu, npu profiles
```

`MAYA AI` contains a space, so `backend_manager.py` locates the folder
(`MAYA_ENGINE_ROOT`, PyInstaller `_MEIPASS`, project root, source root), adds it
to `sys.path`, then imports `Engine`. If the package is absent (stripped
install), the bridge silently falls back to direct HTTP.

## Behaviour

- **status()** is read-only: it checks the CLI, `/api/v1/health`, installed
  backends, and downloaded models. It never loads or unloads.
- **ensure_ready()** is serialised by a lock, cached for
  `health_cache_seconds`, refuses to switch while a reply is streaming
  (`engine_busy`), unloads, loads the selected profile, waits for
  `backend_health=ready`, and sends a tiny chat probe.
- **Fallback** happens at most one step on load/probe failure and reports
  `fallback_from`.
- **Missing pieces** return `backend_missing` / `model_missing` with the exact
  `lemonade` command; nothing is downloaded or installed automatically.
- **Lemonade down** returns `server_down`; the server is never auto-started.

## Error codes

| Code | Meaning |
|---|---|
| `engine_unavailable` | Lemonade CLI not found |
| `server_down` | Lemonade HTTP unreachable |
| `backend_missing` | Backend recipe not installed |
| `model_missing` | Model not downloaded |
| `load_failed` | Load/probe failed on every candidate |
| `verify_failed` | Model did not reach `backend_health=ready` |
| `engine_busy` | A reply is streaming; retry later |
| `unknown_backend` | Not one of auto/cpu/gpu/npu |

## Chat integration

`EngineBridge.chat()` / `chat_stream()` call `_ensure_backend()` before the
request and retry once with a forced reload on `ConnectError` / `ReadError` /
`RemoteProtocolError` (Lemonade may unload between health and request).
`health()` adds `hardware`, `backend`, `device`, `recipe`, `engine_model`,
`engine_ready`, `fallback_from`, `backend_error`, `backend_error_code`, and
`backends` when `backend_control` is on.

## Tests

```powershell
$env:MAYA_AI_HOME = "...\MAYA AI"
& "...\WINDOWS APPLICATION\windows\.venv\Scripts\python.exe" -m pytest JARVIS/custom/tests/test_engine.py -v
```

8 tests: settings, error type, health, model list, real chat, streaming,
graceful failure with the server down, and the OpenJarvis path.

## Manual verification

```powershell
maya engine status
maya engine status --hardware npu
maya engine use gpu
maya engine use npu
maya engine use auto
maya engine bench --runs 3
maya engine bench --runs 1 --hardware npu
```

`engine use` is one-shot; persist a choice with `engine.hardware` in
settings.yaml or Settings → AI Engine → Hardware.
