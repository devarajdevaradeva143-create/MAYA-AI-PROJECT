# MAYA AI Engine

Local inference backend selector for Lemonade Server. Picks CPU, GPU (Vulkan),
or NPU (FastFlowLM) automatically, loads and verifies the model, and falls back
one step if a backend fails.

```
Engine/
├─ __init__.py       Public API: EngineManager, detect_hardware
├─ models.py         Dataclasses, backend profiles, error codes
├─ hardware.py       CPU / GPU / NPU detection (cached)
├─ lemonade.py       Lemonade CLI + HTTP client, table parsers
├─ manager.py        Resolution, load, verify, fallback, status cache
└─ backends/
   ├─ base.py        Shared Backend dataclass
   ├─ cpu/           llama.cpp CPU      (llamacpp:cpu,    Qwen3.5-2B-GGUF)
   ├─ gpu/           llama.cpp Vulkan   (llamacpp:vulkan, Qwen3.5-2B-GGUF)
   └─ npu/           FastFlowLM NPU     (flm:npu,         qwen3.5-2b-FLM)
```

## How selection works

1. **auto** tries GPU → NPU → CPU and uses the first backend that is installed
   **and** has its model downloaded. The already-loaded model is verified via
   `/api/v1/health` (`model_name`, `device`, `recipe`, `backend_health=ready`).
2. **cpu / gpu / npu** force one backend. If it is missing, status reports
   `backend_missing` / `model_missing` with the exact `lemonade` command.
3. On load failure, the manager tries the next backend once (local fallback)
   and reports `fallback_from`.

Nothing is downloaded or installed automatically.

## Usage

```python
import sys
sys.path.insert(0, r"...\MAYA AI")
from Engine import EngineManager

manager = EngineManager()            # reads settings.yaml
status = manager.status()            # read-only, never loads
status = manager.ensure_ready()      # loads + verifies (cached 30 s)
status = manager.switch("npu")       # force and load
```

Through the JARVIS locator (handles the space in `MAYA AI`):

```python
from custom.engine.backend_manager import get_manager
manager = get_manager()
```

## CLI

```powershell
maya engine status
maya engine use auto|cpu|gpu|npu
maya engine bench --runs 3
```

## Settings

`MAYA AI/config/settings.yaml`:

```yaml
engine:
  hardware: auto          # auto | cpu | gpu | npu
  backend_control: true   # load/verify selected backend before chat
  npu_model: qwen3.5-2b-FLM
  ctx_size: 4096
  load_timeout: 300
  verify_timeout: 240
  health_cache_seconds: 30
  model: Qwen3.5-2B-GGUF
```

When `backend_control` is `false`, chat behaves exactly like the old direct
HTTP path (no model switching).

## Backend install / model pull

```powershell
lemonade backends install llamacpp:vulkan   # GPU
lemonade backends install llamacpp:cpu      # CPU
lemonade backends install flm:npu           # NPU
lemonade pull Qwen3.5-2B-GGUF --source huggingface
lemonade pull qwen3.5-2b-FLM --source huggingface
```

Lemonade is never auto-started; when the server is down the status reports
`server_down` and chat returns a clear error.
