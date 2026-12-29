# Maya AI native cores (Rust + C++)

The Windows app is a three-language hybrid:

| Layer | Source | Output | Role |
| --- | --- | --- | --- |
| Python | `app/`, `JARVIS/custom` | — | UI, AI orchestration, phone server, fallback reference |
| Rust | `rust/maya_core/` | `bin/maya_core.exe` | Persistent sidecar: PBKDF2-HMAC-SHA256, SHA-256, HMAC-SHA256, OS random |
| C++ | `cpp/maya_native/` | `bin/maya_native.dll` | Mic DSP pipeline (anti-alias → 16 kHz resample → high-pass → normalise), peak/RMS/voiced frames |

Python talks to both through `JARVIS/custom/tools/native_bridge.py`. Every
call falls back to the pure-Python implementation when a binary is missing,
fails or is disabled with `MAYA_DISABLE_NATIVE=1`; the app never stops working.

## Build

```powershell
cd "WINDOWS APPLICATION\windows"
powershell -NoProfile -ExecutionPolicy Bypass -File .\native\build_native.ps1
```

Requires Rust (GNU toolchain on Windows) and MinGW-w64 `g++`. The script
prepends `%USERPROFILE%\.cargo\bin`, `C:\Users\devar\windres_wrap` and
w64devkit (override with `W64DEVKIT_HOME`). `-SkipTests` skips `cargo test`,
`-Clean` removes the Rust target folder first.

Outputs go to `native\bin\` (gitignored). `mayaai.spec` bundles them into
`_internal\native\` inside the one-folder build.

## Rust sidecar protocol

One request per stdin line, one reply per stdout line. Binary arguments are
hex-encoded so secrets never appear in plain text or on the command line.

```text
<id>|<command>|arg|arg|...
<id>|OK|<payload>
<id>|ERR|<message>
```

| Command | Arguments | Reply payload |
| --- | --- | --- |
| `info` | — | `name=maya_core;version=...;abi=1;features=...` |
| `pbkdf2` | `iterations`, `dklen`, `password_hex`, `salt_hex` | derived key hex |
| `sha256` | `data_hex` | 64-char hex |
| `hmac` | `key_hex`, `data_hex` | 64-char hex |
| `random` | `nbytes` (1..1024) | random bytes hex |

`maya_core.exe --version` prints `maya_core 0.1.0` and exits. The bridge keeps
one process alive (lazy spawn, thread-safe, auto-restart once, request
timeout, `CREATE_NO_WINDOW`).

## C++ audio DLL ABI (v1)

Plain C exports, `ctypes`-friendly, statically linked libgcc/libstdc++:

- `int32_t maya_native_abi_version(void)` → `1`
- `const char* maya_native_version(void)` → `"0.1.0"`
- `int32_t maya_audio_pipeline(const int16_t* pcm, int32_t in_samples, int32_t rate, int16_t* out, int32_t out_capacity, int32_t* out_samples, int32_t* raw_peak)` → `0` on success
- `int32_t maya_audio_peak(const int16_t* pcm, int32_t in_samples)`
- `double maya_audio_rms(const int16_t* pcm, int32_t in_samples)`
- `int32_t maya_audio_voiced_frames(const int16_t* pcm, int32_t in_samples, int32_t rate, double threshold_rms)`

`maya_audio_pipeline` reproduces `voice_stt._prepare_for_vosk_python`
numerically (max difference ≤ 2 LSB in the test suite; in practice 0).
Compiled with `-O3 -std=c++17 -shared -ffp-contract=off` so fused multiply-add
cannot drift from Python's IEEE doubles.

## Python bridge

`JARVIS/custom/tools/native_bridge.py` locates binaries in:

1. `MAYA_NATIVE_DIR`
2. `sys._MEIPASS/native` (PyInstaller)
3. `<exe>/native`, `<exe>/_internal/native` (frozen)
4. `WINDOWS APPLICATION/windows/native/bin` (source checkout)

Set `MAYA_DISABLE_NATIVE=1` to force pure Python. Useful entry points:
`native_status()`, `run_self_test()`, `reset_native()`, `close_native()`,
`pbkdf2_sha256()` / `sha256_hex()` / `hmac_sha256_hex()` / `random_hex()`
(fallback-aware) and the `rust_*` / `cpp_*` direct helpers (raise
`NativeUnavailable` when absent).

Users can check the hybrid from the app:

- Settings → General → **Hybrid native core** card (status badges, versions,
  **Run self-test**, **Refresh**)
- CLI: `.\.venv\Scripts\python.exe -m app --native-status`
