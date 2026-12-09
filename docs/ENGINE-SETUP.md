# Maya AI — Engine Setup

> Documents the inference backend + model choice for Maya AI.

## Backend: AMD Lemonade Server

Maya AI uses **AMD Lemonade Server** (already installed locally) as the
inference backend. It runs at `http://localhost:13305` and serves OpenAI-
compatible chat completions. FLM models run on the Ryzen AI NPU (50 TOPS).

- No model download needed — Lemonade serves pre-cached FLM models.
- Ollama is NOT used (not installed, not needed).
- OpenJarvis is available as a fallback engine mode.

## Model selection

| Setting | Value | Reason |
|---|---|---|
| `engine.model` | `maya-4b-FLM` | MAYA 3.0.0 merged weights, NPU via FLM tag `maya:4b` |
| `engine.npu_model` | `maya-4b-FLM` | NPU backend selector |
| `engine.fallback_model` | `Qwen3.5-2B-GGUF` | CPU/GPU fallback (Lemonade llama.cpp) |
| `engine.host` | `http://localhost:13305` | Lemonade server endpoint |
| `engine.mode` | `direct` | HTTP straight to Lemonade (default) |

**Why maya-4b-FLM:** the laptop NPU runs the Maya 3.0.0 merged 4B Q4_K model
(converted to FLM q4nx). It loads in ~40 s and keeps 8k context. The generic
Qwen models stay in the Lemonade catalog for A/B testing.

**Do not download anything.** The custom weights are already in
`C:\Users\devar\.flm\models\Maya-4B-NPU2` and registered in FLM.

## Custom NPU model (`maya:4b`)

- Source: `E:\MAYA-3.0.0\maya-4b-Q4_K_M.gguf` (pendrive, read-only, never modified).
- Converted with the official `ROCm/FLM_Q4NX_Converter` layout: 474 tensors,
  2.562 GiB, names/shapes/dtypes match `Qwen3.5-4B-NPU2`.
- FLM tag: `maya:4b` in `...\flm\npu\model_list.json`; Lemonade id:
  `maya-4b-FLM` (discovered via `flm list --json` on server start).
- Verify: `flm check maya:4b` -> all files present and compatible.
- Registering a new FLM model needs a Lemonade Server restart before the id
  appears in `GET /v1/models`.

## Configuration

All engine settings live in `MAYA AI/config/settings.yaml` under the
`engine:` section. Code reads from there via `custom/config.py` — never
hardcoded:

```yaml
engine:
  mode: direct          # direct | openjarvis
  type: lemonade        # lemonade backend
  host: http://localhost:13305
  model: maya-4b-FLM
  npu_model: maya-4b-FLM
  fallback_model: Qwen3.5-2B-GGUF
  timeout: 60           # seconds (NPU cold start is slow)
  temperature: 0.7
  max_tokens: 512
```

## Engine bridge

Code: `JARVIS/custom/engine/bridge.py`

Two modes:

- **direct** (default): HTTP POST to `http://localhost:13305/v1/chat/completions`
- **openjarvis**: subprocess call to `JARVIS/.venv-engine/Scripts/jarvis.exe ask ...`

If the engine is unreachable, the bridge returns a clear `[engine error]`
message — it never crashes.

## Verified endpoints

- `GET /v1/models` → 200 (lists available FLM models)
- `GET /api/v1/health` → `{"status":"ok", ...}`
- `POST /v1/chat/completions` → works with `maya-4b-FLM` (custom NPU model)

## Verified CLI

```
JARVIS\.venv-engine\Scripts\jarvis.exe ask "text" -e lemonade -m qwen3.5-2b-FLM --no-stream
```

> Don't pass `--agent ''` — PowerShell drops the empty argument and Jarvis
> fails to parse the command.

## Available models (verified on this laptop)

`GET /v1/models` returned 6 models:

| Model | Notes |
|---|---|
| `qwen3.5-2b-FLM` | default — fastest |
| `qwen3-it-4b-FLM` | fallback — better quality, ~22 s/reply |
| `qwen3-8b-FLM` | strongest, but ~45 s/reply on NPU |
| `gemma3-1b-FLM` | tiny |
| `gemma4-it-e2b-FLM` | small instruct |
| `gemma4e-flash-e2b-FLM` | small flash |

## Known quality limit (honest note)

All three Qwen FLM models are **weak in Tamil / Tanglish**. The 8B model also
emits a `<think …>` preamble, which is slow and leaks into the reply.

Mitigation already in code: `custom/engine/bridge.py` strips `<think…>`
blocks before returning text (`_strip_thinking`).

To improve Tamil answers later, either:

1. pick a better Tamil-capable model and update `engine.model` in
   `settings.yaml`, or
2. keep English replies from the NPU model and do Tamil with a dedicated
   Tamil model / cloud command (`maya-cloud`, separate, permission-gated).

Nothing here downloads models automatically.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `[engine error] cannot reach engine` | start Lemonade Server; check `engine.host` |
| reply looks empty | model emitted only `<think>`; try `qwen3-it-4b-FLM` |
| `uv`/`jarvis` exit code 1 but output is fine | harmless — warnings go to stderr |
| `Failed to set up rate limiter: openjarvis_rust` | harmless warning when using `openjarvis` mode |
| slow replies (>30 s) | lower `engine.max_tokens`, or use `qwen3.5-2b-FLM` |
