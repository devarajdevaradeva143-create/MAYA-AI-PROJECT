# -*- mode: python ; coding: utf-8 -*-

import os
from PyInstaller.utils.hooks import collect_all, collect_dynamic_libs

PROJECT_ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
JARVIS_ROOT = os.path.join(PROJECT_ROOT, "JARVIS")
INTEL_ROOT = os.path.join(PROJECT_ROOT, "MAYA INTELLIGENCE")
# Engine package (code only - the 3 GB model folder stays outside the bundle).
MAYA_AI_ROOT = os.path.join(PROJECT_ROOT, "MAYA AI")
ENGINE_ROOT = os.path.join(MAYA_AI_ROOT, "Engine")

# Hybrid native cores (built by native\build_native.ps1) -> _internal\native.
NATIVE_BIN_DIR = os.path.join(SPECPATH, "native", "bin")
NATIVE_BINARIES = []
for _native_name in ("maya_core.exe", "maya_native.dll"):
    _native_path = os.path.join(NATIVE_BIN_DIR, _native_name)
    if os.path.isfile(_native_path):
        NATIVE_BINARIES.append((_native_path, "native"))
    else:
        print(f"[mayaai.spec] WARNING: native binary missing: {_native_path}")

# Vosk ships native DLLs next to its __init__.py; collect them all so the
# frozen build can load libvosk.dll.
vosk_datas, vosk_binaries, vosk_hidden = collect_all("vosk")
# Kuyil TTS deps: cmudict ships data files + metadata; uraikal too.
cmudict_datas, cmudict_binaries, cmudict_hidden = collect_all("cmudict")
uraikal_datas, uraikal_binaries, uraikal_hidden = collect_all("uraikal")
onnx_datas, onnx_binaries, onnx_hidden = collect_all("onnxruntime")
# Voice needs these at runtime: Whisper STT (model + assets), Piper TTS
# (espeakbridge.pyd + espeak-ng-data) and soundfile (libsndfile DLL for Kuyil).
faster_whisper_datas, faster_whisper_binaries, faster_whisper_hidden = collect_all("faster_whisper")
piper_datas, piper_binaries, piper_hidden = collect_all("piper")
soundfile_datas, soundfile_binaries, soundfile_hidden = collect_all("soundfile")
# SciPy 1.18 loads `_cyutility` and the vendored `array_api_compat` package
# from native/dynamic imports that PyInstaller's stock hook misses.
scipy_datas, scipy_binaries, scipy_hidden = collect_all("scipy")
# Internet P2P: aiortc pulls aioice/pyee/cryptography, av and pylibsrtp ship
# native DLLs that the stock hooks can miss in a one-folder build.
aiortc_datas, aiortc_binaries, aiortc_hidden = collect_all("aiortc")
av_datas, av_binaries, av_hidden = collect_all("av")
srtp_datas, srtp_binaries, srtp_hidden = collect_all("pylibsrtp")

# Embedded World Explorer (React + Cesium build); served on loopback by
# app/services/world_explorer_service.py.
WORLD_EXPLORER_DIST = os.path.join(
    PROJECT_ROOT, "WORLD EXPLORER", "frontend", "dist"
)
APP_DATAS = [
    (INTEL_ROOT, "MAYA INTELLIGENCE"),
    (ENGINE_ROOT, os.path.join("MAYA AI", "Engine")),
    # Persona fallback when the frozen build runs without the project tree.
    (
        os.path.join(MAYA_AI_ROOT, "persona"),
        os.path.join("MAYA AI", "persona"),
    ),
    # UI assets (Voice/Chat background photo + icons).
    (
        os.path.join(SPECPATH, "app", "ui", "assets"),
        os.path.join("app", "ui", "assets"),
    ),
    # QML desktop shell (Qt Quick UI).
    (
        os.path.join(SPECPATH, "app", "qml"),
        os.path.join("app", "qml"),
    ),
]
if os.path.isfile(os.path.join(WORLD_EXPLORER_DIST, "index.html")):
    APP_DATAS.append(
        (WORLD_EXPLORER_DIST, os.path.join("app", "world_explorer"))
    )
else:
    print(
        "[mayaai.spec] WARNING: World Explorer build missing; run "
        "`npm run build` in WORLD EXPLORER/frontend"
    )

a = Analysis(
    ['app\\main.py'],
    pathex=[JARVIS_ROOT, INTEL_ROOT],
    binaries=(
        vosk_binaries + cmudict_binaries + uraikal_binaries + onnx_binaries
        + faster_whisper_binaries + piper_binaries + soundfile_binaries
        + scipy_binaries + aiortc_binaries + av_binaries + srtp_binaries
        + NATIVE_BINARIES
    ),
    datas=APP_DATAS + vosk_datas + cmudict_datas + uraikal_datas + onnx_datas \
      + faster_whisper_datas + piper_datas + soundfile_datas + scipy_datas \
      + aiortc_datas + av_datas + srtp_datas,
    hiddenimports=[
        'win32com', 'win32com.client', 'pythoncom', 'pywintypes',
        'custom', 'custom.intelligence_bridge', 'custom.persona.loader',
        'maya_intelligence', 'maya_intelligence.orchestrator',
        'maya_intelligence.language', 'maya_intelligence.adapters',
        'maya_intelligence.engines', 'maya_intelligence.engines.skills',
        'maya_intelligence.memory', 'maya_intelligence.config',
        'numpy', 'numpy._core', 'numpy._core._exceptions', 'numpy._core._multiarray_umath',
        'numpy.core', 'numpy.core.multiarray',
        'vosk',
        'cmudict', 'uraikal', 'uraikal.numbers',
        'torch', 'onnxruntime', 'safetensors', 'safetensors.torch',
        'scipy', 'scipy._cyutility', 'soundfile',
        'aiortc', 'aiortc.codecs', 'aiortc.contrib', 'av', 'asyncio', 'websockets',
        'custom.tools.p2p', 'custom.tools.p2p_tunnel', 'custom.tools.p2p_helper',
        'custom.tools.native_bridge',
        'custom.engine.backend_manager',
        'Engine', 'Engine.manager', 'Engine.lemonade', 'Engine.models', 'Engine.hardware',
        'Engine.backends', 'Engine.backends.base',
        'Engine.backends.cpu', 'Engine.backends.cpu.backend',
        'Engine.backends.gpu', 'Engine.backends.gpu.backend',
        'Engine.backends.npu', 'Engine.backends.npu.backend',
        'faster_whisper', 'piper', 'soundfile',
        # QML desktop shell: hooks collect QtQuick/QtQuickControls2 plugins and
        # the PySide6 qml import tree (Basic style, Layouts, Window).
        'app.ui.qml_app', 'app.ui.qml_bridge',
        'app.services.world_explorer_service',
        'app.ui.pages.world_explorer_page',
        'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtQuickControls2',
        # Embedded World Explorer browser (classic QWebEngineView + QML page).
        'PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets',
        'PySide6.QtWebEngineQuick', 'PySide6.QtWebChannel',
    ] + vosk_hidden + cmudict_hidden + uraikal_hidden + onnx_hidden \
      + faster_whisper_hidden + piper_hidden + soundfile_hidden + scipy_hidden \
      + aiortc_hidden + av_hidden + srtp_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='mayaai',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# One-folder build: no per-launch extraction to %TEMP%, so the app opens fast.
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='mayaai',
)
