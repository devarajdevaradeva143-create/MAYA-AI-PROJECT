"""Bridge to the Maya hybrid native cores (Rust sidecar + C++ audio DLL).

The Windows app is a 3-language hybrid:

- **Python** keeps the UI, AI orchestration and phone server.
- **Rust** (``maya_core.exe``) is a persistent sidecar for PBKDF2-HMAC-SHA256
  PIN hashing, SHA-256, HMAC-SHA256 and OS random bytes. Secrets travel over
  stdin hex-encoded, never on the command line.
- **C++** (``maya_native.dll``) accelerates the microphone DSP pipeline
  (low-pass -> 16 kHz resample -> high-pass -> normalise) and audio analysis.

Binaries live in ``WINDOWS APPLICATION/windows/native/bin`` during development
and in ``_internal/native`` inside the PyInstaller bundle (or any folder set
via ``MAYA_NATIVE_DIR``). When a binary is missing, disabled
(``MAYA_DISABLE_NATIVE=1``) or fails, every public helper falls back to the
pure-Python implementation so the app never stops working.
"""

from __future__ import annotations

import array
import atexit
import ctypes
import hashlib
import hmac
import logging
import math
import os
import platform
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

logger = logging.getLogger("maya.native")

ENV_NATIVE_DIR = "MAYA_NATIVE_DIR"
ENV_DISABLE_NATIVE = "MAYA_DISABLE_NATIVE"

RUST_BINARY_NAME = "maya_core.exe"
CPP_DLL_NAME = "maya_native.dll"
RUST_VERSION = "0.1.0"
CPP_VERSION = "0.1.0"
CPP_ABI_VERSION = 1

DEFAULT_PBKDF2_ITERATIONS = 200_000
AUDIO_OUT_RATE = 16_000

_TRUTHY = {"1", "true", "yes", "on"}


class NativeError(RuntimeError):
    """Native module failed after being found."""


class NativeUnavailable(NativeError):
    """Native module is not built, disabled or could not be loaded."""


# ── Locations ──────────────────────────────────────────────────────────────


def is_disabled() -> bool:
    """True when ``MAYA_DISABLE_NATIVE`` asks for pure-Python fallback."""
    return os.environ.get(ENV_DISABLE_NATIVE, "").strip().lower() in _TRUTHY


def _candidate_dirs() -> list[Path]:
    dirs: list[Path] = []

    def add(path: Path | str | None) -> None:
        if not path:
            return
        candidate = Path(path).expanduser()
        if candidate not in dirs:
            dirs.append(candidate)

    add(os.environ.get(ENV_NATIVE_DIR, "").strip())
    meipass = getattr(sys, "_MEIPASS", "")
    if meipass:
        add(Path(meipass) / "native")
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        add(exe_dir / "native")
        add(exe_dir / "_internal" / "native")
    # Source checkout: JARVIS/custom/tools/native_bridge.py -> repo root.
    here = Path(__file__).resolve()
    if len(here.parents) > 3:
        add(here.parents[3] / "WINDOWS APPLICATION" / "windows" / "native" / "bin")
    return dirs


def find_binary(name: str) -> Path | None:
    """Return the first existing native binary called ``name``."""
    for folder in _candidate_dirs():
        candidate = folder / name
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    return None


def native_dir() -> Path | None:
    """Folder holding the native binaries (or the first existing candidate)."""
    for name in (RUST_BINARY_NAME, CPP_DLL_NAME):
        found = find_binary(name)
        if found is not None:
            return found.parent
    for folder in _candidate_dirs():
        try:
            if folder.is_dir():
                return folder
        except OSError:
            continue
    return None


# ── Rust sidecar ───────────────────────────────────────────────────────────


class _RustWorker:
    """Single persistent ``maya_core.exe`` process with line protocol."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self._lines: queue.Queue[str | None] = queue.Queue()
        self._reader: threading.Thread | None = None
        self._next_id = 0

    def _start_locked(self) -> None:
        exe = find_binary(RUST_BINARY_NAME)
        if exe is None:
            raise NativeUnavailable(f"{RUST_BINARY_NAME} not built")
        kwargs: dict[str, Any] = {}
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            proc = subprocess.Popen(
                [str(exe)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                **kwargs,
            )
        except OSError as exc:
            raise NativeUnavailable(f"cannot start {RUST_BINARY_NAME}: {exc}") from exc

        lines: queue.Queue[str | None] = queue.Queue()

        def pump() -> None:
            stream = proc.stdout
            if stream is None:
                lines.put(None)
                return
            try:
                for raw_line in stream:
                    lines.put(raw_line.rstrip("\r\n"))
            except Exception:  # noqa: BLE001 - process went away
                pass
            finally:
                lines.put(None)

        reader = threading.Thread(target=pump, name="maya-core-reader", daemon=True)
        reader.start()
        self._proc = proc
        self._lines = lines
        self._reader = reader

    def _terminate_locked(self) -> None:
        proc = self._proc
        self._proc = None
        self._reader = None
        if proc is None:
            return
        try:
            if proc.stdin is not None:
                proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=0.5)
        except Exception:  # noqa: BLE001 - fall through to terminate/kill
            try:
                proc.terminate()
            except OSError:
                pass
            try:
                proc.wait(timeout=1.0)
            except Exception:  # noqa: BLE001 - last resort
                try:
                    proc.kill()
                except OSError:
                    pass
                try:
                    proc.wait(timeout=1.0)
                except Exception:  # noqa: BLE001 - nothing else to do
                    pass
        try:
            if proc.stdout is not None:
                proc.stdout.close()
        except OSError:
            pass

    def close(self) -> None:
        with self._lock:
            self._terminate_locked()

    def request(self, cmd: str, *args: str, timeout: float = 15.0) -> str:
        if is_disabled():
            raise NativeUnavailable("native core disabled by MAYA_DISABLE_NATIVE")
        with self._lock:
            return self._request_locked(cmd, args, timeout)

    def _request_locked(self, cmd: str, args: tuple[str, ...], timeout: float) -> str:
        for attempt in range(2):
            if self._proc is None or self._proc.poll() is not None:
                self._terminate_locked()
                self._start_locked()
            assert self._proc is not None
            assert self._proc.stdin is not None
            self._next_id += 1
            request_id = str(self._next_id)
            line = "|".join((request_id, cmd, *args))
            try:
                self._proc.stdin.write(line + "\n")
                self._proc.stdin.flush()
            except (BrokenPipeError, OSError) as exc:
                self._terminate_locked()
                if attempt == 0:
                    continue
                raise NativeUnavailable(f"{RUST_BINARY_NAME} pipe failed: {exc}") from exc

            deadline = time.monotonic() + timeout
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    self._terminate_locked()
                    raise NativeError(f"{RUST_BINARY_NAME} timed out after {timeout:.1f}s")
                try:
                    reply = self._lines.get(timeout=remaining)
                except queue.Empty:
                    continue
                if reply is None:
                    self._terminate_locked()
                    if attempt == 0:
                        break
                    raise NativeUnavailable(f"{RUST_BINARY_NAME} exited unexpectedly")
                parts = reply.split("|", 2)
                if len(parts) == 3 and parts[0] == request_id:
                    if parts[1] == "OK":
                        return parts[2]
                    raise NativeError(parts[2] or f"{RUST_BINARY_NAME} error")
                # A stale reply from an earlier timed-out request: keep waiting.
        raise NativeUnavailable(f"{RUST_BINARY_NAME} unavailable")


_RUST = _RustWorker()


def _arg_hex(value: str | bytes | bytearray | memoryview) -> str:
    if isinstance(value, str):
        return value.encode("utf-8").hex()
    return bytes(value).hex()


def _to_bytes(value: str | bytes | bytearray | memoryview) -> bytes:
    if isinstance(value, str):
        return value.encode("utf-8")
    return bytes(value)


def _checked_hex(payload: str, expected_len: int) -> str:
    value = payload.strip().lower()
    if len(value) != expected_len:
        raise NativeError(f"unexpected reply length ({len(value)}, expected {expected_len})")
    try:
        bytes.fromhex(value)
    except ValueError as exc:
        raise NativeError("reply was not valid hex") from exc
    return value


def rust_info() -> dict[str, Any]:
    """Ask the Rust sidecar for its name, version and features."""
    payload = _RUST.request("info", timeout=5.0)
    info: dict[str, Any] = {}
    for part in payload.split(";"):
        if "=" in part:
            key, value = part.split("=", 1)
            info[key.strip()] = value.strip()
    return info


def rust_pbkdf2_sha256(
    password: str | bytes,
    salt: str | bytes,
    iterations: int = DEFAULT_PBKDF2_ITERATIONS,
    dklen: int = 32,
) -> str:
    """PBKDF2-HMAC-SHA256 via the Rust sidecar (raises if unavailable)."""
    iterations = int(iterations)
    dklen = int(dklen)
    payload = _RUST.request(
        "pbkdf2", str(iterations), str(dklen), _arg_hex(password), _arg_hex(salt)
    )
    return _checked_hex(payload, dklen * 2)


def rust_sha256_hex(data: str | bytes | bytearray | memoryview) -> str:
    """SHA-256 hex digest via the Rust sidecar (raises if unavailable)."""
    return _checked_hex(_RUST.request("sha256", _arg_hex(data)), 64)


def rust_hmac_sha256_hex(
    key: str | bytes | bytearray | memoryview, data: str | bytes | bytearray | memoryview
) -> str:
    """HMAC-SHA256 hex digest via the Rust sidecar (raises if unavailable)."""
    return _checked_hex(_RUST.request("hmac", _arg_hex(key), _arg_hex(data)), 64)


def rust_random_hex(nbytes: int = 16) -> str:
    """OS random bytes as hex via the Rust sidecar (raises if unavailable)."""
    nbytes = int(nbytes)
    if nbytes < 1 or nbytes > 1024:
        raise ValueError("nbytes must be between 1 and 1024")
    return _checked_hex(_RUST.request("random", str(nbytes)), nbytes * 2)


# ── C++ audio DLL ──────────────────────────────────────────────────────────

_CPP_LOCK = threading.Lock()
_CPP_LIB: Any = None
_CPP_LIB_PATH = ""
_CPP_ERROR = ""


def _configure_cpp(lib: Any) -> None:
    lib.maya_native_abi_version.argtypes = []
    lib.maya_native_abi_version.restype = ctypes.c_int32
    lib.maya_native_version.argtypes = []
    lib.maya_native_version.restype = ctypes.c_char_p
    lib.maya_audio_pipeline.argtypes = [
        ctypes.POINTER(ctypes.c_int16),
        ctypes.c_int32,
        ctypes.c_int32,
        ctypes.POINTER(ctypes.c_int16),
        ctypes.c_int32,
        ctypes.POINTER(ctypes.c_int32),
        ctypes.POINTER(ctypes.c_int32),
    ]
    lib.maya_audio_pipeline.restype = ctypes.c_int32
    lib.maya_audio_peak.argtypes = [ctypes.POINTER(ctypes.c_int16), ctypes.c_int32]
    lib.maya_audio_peak.restype = ctypes.c_int32
    lib.maya_audio_rms.argtypes = [ctypes.POINTER(ctypes.c_int16), ctypes.c_int32]
    lib.maya_audio_rms.restype = ctypes.c_double
    lib.maya_audio_voiced_frames.argtypes = [
        ctypes.POINTER(ctypes.c_int16),
        ctypes.c_int32,
        ctypes.c_int32,
        ctypes.c_double,
    ]
    lib.maya_audio_voiced_frames.restype = ctypes.c_int32

    abi = int(lib.maya_native_abi_version())
    if abi != CPP_ABI_VERSION:
        raise NativeUnavailable(
            f"{CPP_DLL_NAME} ABI {abi} does not match expected ABI {CPP_ABI_VERSION}"
        )


def _get_cpp() -> Any:
    global _CPP_LIB, _CPP_LIB_PATH, _CPP_ERROR
    if is_disabled():
        raise NativeUnavailable("native core disabled by MAYA_DISABLE_NATIVE")
    with _CPP_LOCK:
        dll = find_binary(CPP_DLL_NAME)
        key = str(dll) if dll is not None else ""
        if _CPP_LIB is not None and _CPP_LIB_PATH == key:
            return _CPP_LIB
        if dll is None:
            raise NativeUnavailable(f"{CPP_DLL_NAME} not built")
        if _CPP_ERROR and _CPP_LIB_PATH == key:
            raise NativeUnavailable(_CPP_ERROR)
        try:
            lib = ctypes.CDLL(key)
            _configure_cpp(lib)
        except NativeUnavailable as exc:
            _CPP_LIB = None
            _CPP_LIB_PATH = key
            _CPP_ERROR = str(exc)
            raise
        except Exception as exc:  # noqa: BLE001 - wrong arch, missing export, ...
            _CPP_LIB = None
            _CPP_LIB_PATH = key
            _CPP_ERROR = f"cannot load {CPP_DLL_NAME}: {exc}"
            raise NativeUnavailable(_CPP_ERROR) from exc
        _CPP_LIB = lib
        _CPP_LIB_PATH = key
        _CPP_ERROR = ""
        return lib


class _AudioCore:
    """Thin ctypes wrapper around the exported C ABI (lazy-loaded DLL)."""

    def info(self) -> dict[str, Any]:
        lib = _get_cpp()
        raw_version = lib.maya_native_version()
        version = raw_version.decode("utf-8", "replace") if isinstance(raw_version, bytes) else str(raw_version)
        return {
            "name": "maya_native",
            "version": version,
            "abi": int(lib.maya_native_abi_version()),
        }

    @staticmethod
    def _samples(pcm: Any) -> array.array:
        if isinstance(pcm, array.array):
            if pcm.typecode != "h":
                raise TypeError("PCM array must have typecode 'h' (16-bit signed samples)")
            return pcm
        if isinstance(pcm, (bytes, bytearray, memoryview)):
            raw = bytes(pcm)
            if len(raw) % 2:
                raise ValueError("PCM byte length must be even (16-bit samples)")
            samples = array.array("h")
            samples.frombytes(raw)
            return samples
        if isinstance(pcm, (list, tuple)):
            return array.array("h", pcm)
        raise TypeError("PCM must be bytes, an array('h') or a sequence of int16 samples")

    def pipeline(self, pcm: Any, rate: int = 48_000) -> tuple[array.array, int]:
        rate = int(rate)
        if rate <= 0:
            raise ValueError("rate must be positive")
        samples = self._samples(pcm)
        count = len(samples)
        if count == 0:
            return array.array("h"), 0
        lib = _get_cpp()
        capacity = max(1, int(count * AUDIO_OUT_RATE / rate) + 2)
        out_buf = (ctypes.c_int16 * capacity)()
        out_samples = ctypes.c_int32(0)
        raw_peak = ctypes.c_int32(0)
        in_buf = (ctypes.c_int16 * count).from_buffer(samples)
        rc = lib.maya_audio_pipeline(
            in_buf,
            count,
            rate,
            out_buf,
            capacity,
            ctypes.byref(out_samples),
            ctypes.byref(raw_peak),
        )
        if rc != 0:
            raise NativeError(f"maya_audio_pipeline failed (code {rc})")
        produced = int(out_samples.value)
        if produced < 0 or produced > capacity:
            raise NativeError("maya_audio_pipeline returned an invalid sample count")
        out = array.array("h")
        if produced:
            out.frombytes(memoryview(out_buf).cast("B")[: produced * 2].tobytes())
        return out, int(raw_peak.value)

    def peak(self, pcm: Any) -> int:
        samples = self._samples(pcm)
        count = len(samples)
        if count == 0:
            return 0
        lib = _get_cpp()
        in_buf = (ctypes.c_int16 * count).from_buffer(samples)
        return int(lib.maya_audio_peak(in_buf, count))

    def rms(self, pcm: Any) -> float:
        samples = self._samples(pcm)
        count = len(samples)
        if count == 0:
            return 0.0
        lib = _get_cpp()
        in_buf = (ctypes.c_int16 * count).from_buffer(samples)
        return float(lib.maya_audio_rms(in_buf, count))

    def voiced_frames(self, pcm: Any, rate: int = 48_000, threshold_rms: float = 250.0) -> int:
        rate = int(rate)
        if rate <= 0:
            raise ValueError("rate must be positive")
        samples = self._samples(pcm)
        count = len(samples)
        if count == 0:
            return 0
        lib = _get_cpp()
        in_buf = (ctypes.c_int16 * count).from_buffer(samples)
        return int(lib.maya_audio_voiced_frames(in_buf, count, rate, float(threshold_rms)))


_AUDIO = _AudioCore()


def cpp_info() -> dict[str, Any]:
    """Return name/version/ABI of the loaded C++ audio DLL."""
    return _AUDIO.info()


def cpp_audio_pipeline(pcm: Any, rate: int = 48_000) -> tuple[array.array, int]:
    """Run the full mic DSP pipeline in C++ (raises if unavailable)."""
    return _AUDIO.pipeline(pcm, rate)


def cpp_audio_peak(pcm: Any) -> int:
    """Raw peak absolute sample value (raises if unavailable)."""
    return _AUDIO.peak(pcm)


def cpp_audio_rms(pcm: Any) -> float:
    """RMS level in int16 sample units (raises if unavailable)."""
    return _AUDIO.rms(pcm)


def cpp_audio_voiced_frames(pcm: Any, rate: int = 48_000, threshold_rms: float = 250.0) -> int:
    """Count 20 ms frames with RMS >= threshold (raises if unavailable)."""
    return _AUDIO.voiced_frames(pcm, rate, threshold_rms)


# ── Native-first helpers with Python fallback ──────────────────────────────


def pbkdf2_sha256(
    password: str,
    salt: str,
    iterations: int = DEFAULT_PBKDF2_ITERATIONS,
    dklen: int = 32,
) -> str:
    """PBKDF2-HMAC-SHA256 hex digest; Rust first, hashlib fallback."""
    iterations = int(iterations)
    dklen = int(dklen)
    try:
        return rust_pbkdf2_sha256(password, salt, iterations=iterations, dklen=dklen)
    except Exception as exc:  # noqa: BLE001 - never break PIN hashing
        logger.debug("Rust PBKDF2 unavailable, using hashlib: %s", exc)
    return hashlib.pbkdf2_hmac(
        "sha256",
        str(password).encode("utf-8"),
        str(salt).encode("utf-8"),
        iterations,
        dklen=dklen,
    ).hex()


def sha256_hex(data: str | bytes | bytearray | memoryview) -> str:
    """SHA-256 hex digest; Rust first, hashlib fallback."""
    try:
        return rust_sha256_hex(data)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Rust SHA-256 unavailable, using hashlib: %s", exc)
    return hashlib.sha256(_to_bytes(data)).hexdigest()


def hmac_sha256_hex(
    key: str | bytes | bytearray | memoryview, data: str | bytes | bytearray | memoryview
) -> str:
    """HMAC-SHA256 hex digest; Rust first, stdlib hmac fallback."""
    try:
        return rust_hmac_sha256_hex(key, data)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Rust HMAC unavailable, using hmac: %s", exc)
    return hmac.new(_to_bytes(key), _to_bytes(data), hashlib.sha256).hexdigest()


def random_hex(nbytes: int = 16) -> str:
    """Cryptographically secure random hex; Rust first, os.urandom fallback."""
    nbytes = int(nbytes)
    try:
        return rust_random_hex(nbytes)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Rust random unavailable, using os.urandom: %s", exc)
    return os.urandom(nbytes).hex()


# ── Status, self-test and lifecycle ────────────────────────────────────────


def _backend_entry(name: str) -> dict[str, Any]:
    return {
        "name": name,
        "available": False,
        "active": False,
        "version": "",
        "path": "",
        "detail": "",
    }


def native_status() -> dict[str, Any]:
    """Live availability report for Python (always on), Rust and C++."""
    disabled = is_disabled()
    folder = native_dir()
    python_entry = _backend_entry("Python")
    python_entry.update(
        available=True,
        active=True,
        version=platform.python_version(),
        path=sys.executable,
        detail="UI, AI orchestration and phone server",
    )
    rust_entry = _backend_entry("Rust core")
    rust_entry["detail"] = "PBKDF2-SHA256, SHA-256, HMAC-SHA256 and OS random"
    cpp_entry = _backend_entry("C++ audio core")
    cpp_entry["detail"] = "Mic DSP pipeline, peak, RMS and voice activity"

    rust_exe = find_binary(RUST_BINARY_NAME)
    if rust_exe is not None:
        rust_entry["path"] = str(rust_exe)
    cpp_dll = find_binary(CPP_DLL_NAME)
    if cpp_dll is not None:
        cpp_entry["path"] = str(cpp_dll)

    if disabled:
        rust_entry["detail"] = "Disabled by MAYA_DISABLE_NATIVE"
        cpp_entry["detail"] = "Disabled by MAYA_DISABLE_NATIVE"
    else:
        if rust_exe is None:
            rust_entry["detail"] = f"{RUST_BINARY_NAME} not built"
        else:
            try:
                info = rust_info()
                rust_entry.update(
                    available=True,
                    active=True,
                    version=str(info.get("version") or ""),
                    detail="Persistent sidecar: PBKDF2-SHA256, SHA-256, HMAC, random",
                )
            except Exception as exc:  # noqa: BLE001 - shown in the status card
                rust_entry["detail"] = str(exc) or f"{RUST_BINARY_NAME} failed"
        if cpp_dll is None:
            cpp_entry["detail"] = f"{CPP_DLL_NAME} not built"
        else:
            try:
                info = cpp_info()
                cpp_entry.update(
                    available=True,
                    active=True,
                    version=str(info.get("version") or ""),
                    detail="Native mic DSP pipeline, peak, RMS and voice activity",
                )
            except Exception as exc:  # noqa: BLE001 - shown in the status card
                cpp_entry["detail"] = str(exc) or f"{CPP_DLL_NAME} failed"

    return {
        "disabled": disabled,
        "dir": str(folder) if folder is not None else "",
        "python": python_entry,
        "rust": rust_entry,
        "cpp": cpp_entry,
    }


def _self_test_summary(result: dict[str, Any]) -> str:
    if result.get("disabled"):
        return "Native cores are disabled - Python fallback is active."
    rust = result.get("rust", {})
    cpp = result.get("cpp", {})
    rust_avail = bool(rust.get("available"))
    cpp_avail = bool(cpp.get("available"))
    failed: list[str] = []
    if rust_avail and rust.get("passed") is False:
        failed.append(f"Rust ({rust.get('error') or 'failed'})")
    if cpp_avail and cpp.get("passed") is False:
        failed.append(f"C++ ({cpp.get('error') or 'failed'})")
    if failed:
        return (
            "Native self-test failed: "
            + "; ".join(failed)
            + ". Python fallback is still active."
        )
    if not rust_avail and not cpp_avail:
        return "Native modules are not built - Python fallback is active."
    if rust_avail and rust.get("passed") and cpp_avail and cpp.get("passed"):
        rust_ms = rust.get("ms")
        cpp_ms = cpp.get("ms")
        speedup = cpp.get("speedup")
        parts: list[str] = []
        if rust_ms is not None:
            parts.append(f"Rust PBKDF2 {float(rust_ms):.0f} ms")
        if cpp_ms is not None:
            extra = ""
            if speedup is not None and float(speedup) > 0:
                extra = f", {float(speedup):.0f}x faster than Python"
            parts.append(f"C++ mic DSP {float(cpp_ms):.2f} ms{extra}")
        return "All native cores passed - " + ", ".join(parts) + "."
    parts = []
    if rust_avail and rust.get("passed"):
        parts.append(f"Rust passed ({float(rust.get('ms') or 0.0):.0f} ms)")
    else:
        parts.append("Rust fallback")
    if cpp_avail and cpp.get("passed"):
        parts.append(f"C++ passed ({float(cpp.get('ms') or 0.0):.2f} ms)")
    else:
        parts.append("C++ fallback")
    return "Partial hybrid mode - " + ", ".join(parts) + "."


def run_self_test() -> dict[str, Any]:
    """Exercise every native core and compare it with the Python reference."""
    result: dict[str, Any] = {
        "ok": True,
        "disabled": is_disabled(),
        "rust": {
            "available": False,
            "passed": None,
            "ms": None,
            "python_ms": None,
            "error": None,
        },
        "cpp": {
            "available": False,
            "passed": None,
            "ms": None,
            "python_ms": None,
            "max_diff": None,
            "speedup": None,
            "error": None,
        },
    }

    # -- Rust: PBKDF2-SHA256 + SHA-256 + HMAC + random ---------------------
    rust = result["rust"]
    try:
        password = "maya-selftest-1234"
        salt = "00112233445566778899aabbccddeeff"
        started = time.perf_counter()
        digest = rust_pbkdf2_sha256(password, salt, DEFAULT_PBKDF2_ITERATIONS, 32)
        rust["ms"] = round((time.perf_counter() - started) * 1000.0, 2)
        started = time.perf_counter()
        expected = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            DEFAULT_PBKDF2_ITERATIONS,
        ).hex()
        rust["python_ms"] = round((time.perf_counter() - started) * 1000.0, 2)
        sha_ok = rust_sha256_hex("maya") == hashlib.sha256(b"maya").hexdigest()
        hmac_ok = (
            rust_hmac_sha256_hex("maya-key", "maya-data")
            == hmac.new(b"maya-key", b"maya-data", hashlib.sha256).hexdigest()
        )
        random_ok = len(rust_random_hex(16)) == 32
        rust["available"] = True
        rust["passed"] = bool(digest == expected and sha_ok and hmac_ok and random_ok)
        if not rust["passed"]:
            rust["error"] = "output mismatch against Python"
    except NativeUnavailable as exc:
        rust["error"] = str(exc) or "unavailable"
    except Exception as exc:  # noqa: BLE001 - reported in the result
        rust["available"] = True
        rust["passed"] = False
        rust["error"] = str(exc) or type(exc).__name__

    # -- C++: full mic DSP pipeline + analysis -----------------------------
    cpp = result["cpp"]
    try:
        cpp_info()
        rate = 48_000
        samples = array.array(
            "h",
            (
                int(12_000.0 * math.sin(2.0 * math.pi * 440.0 * i / rate))
                for i in range(rate)
            ),
        )
        raw = samples.tobytes()
        started = time.perf_counter()
        out, peak = cpp_audio_pipeline(raw, rate)
        cpp["ms"] = round((time.perf_counter() - started) * 1000.0, 2)
        voiced_ok = cpp_audio_voiced_frames(raw, rate, 250.0) == 50
        rms_ok = cpp_audio_rms(raw) > 0.0
        try:
            from .voice_stt import _prepare_for_vosk_python

            started = time.perf_counter()
            py_out, py_peak = _prepare_for_vosk_python(raw, rate)
            cpp["python_ms"] = round((time.perf_counter() - started) * 1000.0, 2)
            if len(out) == len(py_out):
                max_diff = max(
                    (
                        abs(int(left) - int(right))
                        for left, right in zip(out, py_out, strict=True)
                    ),
                    default=0,
                )
            else:
                max_diff = 32_767
            cpp["max_diff"] = max_diff
            pipeline_ok = len(out) == len(py_out) and peak == py_peak and max_diff <= 2
            if cpp["ms"] and cpp["ms"] > 0 and cpp["python_ms"] is not None:
                cpp["speedup"] = round(float(cpp["python_ms"]) / float(cpp["ms"]), 1)
        except Exception:  # noqa: BLE001 - reference unavailable; sanity-check only
            pipeline_ok = len(out) > 0 and peak > 0
        cpp["available"] = True
        cpp["passed"] = bool(pipeline_ok and voiced_ok and rms_ok)
        if not cpp["passed"]:
            cpp["error"] = "output mismatch against Python reference"
    except NativeUnavailable as exc:
        cpp["error"] = str(exc) or "unavailable"
    except Exception as exc:  # noqa: BLE001 - reported in the result
        cpp["available"] = True
        cpp["passed"] = False
        cpp["error"] = str(exc) or type(exc).__name__

    if (rust["available"] and rust["passed"] is False) or (
        cpp["available"] and cpp["passed"] is False
    ):
        result["ok"] = False
    result["summary"] = _self_test_summary(result)
    return result


def reset_native() -> None:
    """Drop cached worker/DLL state (e.g. after rebuilding native binaries)."""
    global _CPP_LIB, _CPP_LIB_PATH, _CPP_ERROR
    _RUST.close()
    with _CPP_LOCK:
        _CPP_LIB = None
        _CPP_LIB_PATH = ""
        _CPP_ERROR = ""


def close_native() -> None:
    """Stop the Rust sidecar; safe to call at interpreter shutdown."""
    try:
        _RUST.close()
    except Exception:  # noqa: BLE001 - best effort cleanup
        pass


atexit.register(close_native)
