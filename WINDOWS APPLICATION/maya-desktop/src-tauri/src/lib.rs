//! Maya AI Desktop — Tauri 2 shell.
//!
//! The shell owns the window, system tray and lifecycle. On startup it spawns
//! the existing Python services as a localhost-only bridge (`app.bridge_server`)
//! using the Windows app's virtual environment, reads the random bearer token
//! from stdout, and exposes it to the React frontend through `bridge_status`.
//! Closing the window hides it to the tray (configurable); quitting kills the
//! sidecar (the sidecar also watches our PID as a safety net).

use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{mpsc, Arc, Mutex};
use std::time::{Duration, Instant};

use serde::Serialize;
use tauri::menu::{MenuBuilder, MenuItemBuilder};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Emitter, Manager, RunEvent, State, WindowEvent};

#[cfg(windows)]
use std::os::windows::process::CommandExt;

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

const READY_PREFIX: &str = "MAYA_BRIDGE_READY ";

#[derive(Clone, Serialize)]
struct BridgeStatus {
    state: String,
    base_url: Option<String>,
    token: Option<String>,
    error: Option<String>,
}

impl BridgeStatus {
    fn starting() -> Self {
        Self {
            state: "starting".into(),
            base_url: None,
            token: None,
            error: None,
        }
    }

    fn ready(port: u16, token: String) -> Self {
        Self {
            state: "ready".into(),
            base_url: Some(format!("http://127.0.0.1:{port}")),
            token: Some(token),
            error: None,
        }
    }

    fn error(message: impl Into<String>) -> Self {
        Self {
            state: "error".into(),
            base_url: None,
            token: None,
            error: Some(message.into()),
        }
    }
}

struct AppState {
    bridge: Mutex<BridgeStatus>,
    child: Mutex<Option<Child>>,
    close_to_tray: AtomicBool,
}

/* ── bridge discovery ─────────────────────────────────────────────────── */

fn is_windows_app_dir(path: &Path) -> bool {
    path.join("app").join("bridge_server.py").is_file()
}

fn find_windows_dir() -> Result<PathBuf, String> {
    if let Ok(explicit) = std::env::var("MAYA_WINDOWS_DIR") {
        let path = PathBuf::from(&explicit);
        if is_windows_app_dir(&path) {
            return Ok(path);
        }
        return Err(format!(
            "MAYA_WINDOWS_DIR is set to `{explicit}` but app/bridge_server.py was not found there."
        ));
    }

    let mut candidates: Vec<PathBuf> = Vec::new();

    // Development / cargo run: <repo>/WINDOWS APPLICATION/maya-desktop/src-tauri
    if let Ok(manifest) = std::env::var("CARGO_MANIFEST_DIR") {
        let base = PathBuf::from(manifest);
        if let Some(app_dir) = base.parent().and_then(|p| p.parent()) {
            candidates.push(app_dir.join("windows"));
        }
    }

    // Installed exe: walk up from the executable and probe common layouts.
    if let Ok(exe) = std::env::current_exe() {
        let mut current = exe.parent().map(|p| p.to_path_buf());
        for _ in 0..7 {
            let Some(dir) = current else { break };
            candidates.push(dir.join("windows"));
            candidates.push(dir.join("resources").join("windows"));
            candidates.push(dir.join("_up_").join("windows"));
            if is_windows_app_dir(&dir) {
                candidates.push(dir.clone());
            }
            current = dir.parent().map(|p| p.to_path_buf());
        }
    }

    if let Some(found) = candidates.iter().find(|path| is_windows_app_dir(path)) {
        return Ok(found.clone());
    }

    let looked: Vec<String> = candidates
        .iter()
        .take(8)
        .map(|path| path.display().to_string())
        .collect();
    Err(format!(
        "Could not find the Windows app folder (app/bridge_server.py). Looked near: {}. Set MAYA_WINDOWS_DIR to override.",
        looked.join("; ")
    ))
}

fn find_python(windows_dir: &Path) -> PathBuf {
    if let Ok(explicit) = std::env::var("MAYA_PYTHON") {
        if !explicit.trim().is_empty() {
            return PathBuf::from(explicit);
        }
    }
    let venv = windows_dir
        .join(".venv")
        .join("Scripts")
        .join("python.exe");
    if venv.is_file() {
        return venv;
    }
    PathBuf::from("python")
}

/* ── bridge lifecycle ─────────────────────────────────────────────────── */

fn fail_bridge(app: &AppHandle, state: &Arc<AppState>, message: impl Into<String>) {
    {
        let mut slot = state.child.lock().unwrap();
        if let Some(mut child) = slot.take() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
    let status = BridgeStatus::error(message);
    *state.bridge.lock().unwrap() = status.clone();
    let _ = app.emit("bridge-status", &status);
}

fn spawn_bridge(app: AppHandle, state: Arc<AppState>) {
    {
        let mut slot = state.child.lock().unwrap();
        if let Some(mut old) = slot.take() {
            let _ = old.kill();
            let _ = old.wait();
        }
    }

    let starting = BridgeStatus::starting();
    *state.bridge.lock().unwrap() = starting.clone();
    let _ = app.emit("bridge-status", &starting);

    std::thread::spawn(move || {
        let windows_dir = match find_windows_dir() {
            Ok(dir) => dir,
            Err(message) => {
                fail_bridge(&app, &state, message);
                return;
            }
        };
        let python = find_python(&windows_dir);

        let mut command = Command::new(&python);
        command
            .arg("-m")
            .arg("app.bridge_server")
            .arg("--port")
            .arg("0")
            .arg("--parent-pid")
            .arg(std::process::id().to_string())
            .current_dir(&windows_dir)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .env("PYTHONUNBUFFERED", "1")
            .env("PYTHONIOENCODING", "utf-8");
        #[cfg(windows)]
        command.creation_flags(CREATE_NO_WINDOW);

        let mut child = match command.spawn() {
            Ok(child) => child,
            Err(error) => {
                fail_bridge(
                    &app,
                    &state,
                    format!(
                        "Could not start the Python bridge with `{}`: {error}",
                        python.display()
                    ),
                );
                return;
            }
        };

        let stdout = child.stdout.take();
        let stderr = child.stderr.take();
        *state.child.lock().unwrap() = Some(child);

        // Always drain stderr so a full pipe can never block the sidecar.
        if let Some(stderr) = stderr {
            std::thread::spawn(move || {
                for line in BufReader::new(stderr).lines().map_while(Result::ok) {
                    eprintln!("[maya-bridge] {line}");
                }
            });
        }

        let Some(stdout) = stdout else {
            fail_bridge(&app, &state, "Python bridge has no stdout pipe.");
            return;
        };

        let (tx, rx) = mpsc::channel::<String>();
        std::thread::spawn(move || {
            // Keep draining until EOF even after the receiver is dropped.
            for line in BufReader::new(stdout).lines().map_while(Result::ok) {
                let _ = tx.send(line);
            }
        });

        let deadline = Instant::now() + Duration::from_secs(60);
        loop {
            let remaining = deadline.saturating_duration_since(Instant::now());
            if remaining.is_zero() {
                fail_bridge(
                    &app,
                    &state,
                    "The Python bridge did not report ready within 60 seconds.",
                );
                return;
            }
            match rx.recv_timeout(remaining) {
                Ok(line) => {
                    if let Some(rest) = line.strip_prefix(READY_PREFIX) {
                        let mut parts = rest.split_whitespace();
                        let port = parts.next().and_then(|value| value.parse::<u16>().ok());
                        let token = parts.next().map(str::to_string);
                        if let (Some(port), Some(token)) = (port, token) {
                            let status = BridgeStatus::ready(port, token);
                            *state.bridge.lock().unwrap() = status.clone();
                            let _ = app.emit("bridge-status", &status);
                            return;
                        }
                        fail_bridge(&app, &state, "Bridge ready line was malformed.");
                        return;
                    }
                    if !line.trim().is_empty() {
                        eprintln!("[maya-bridge] {line}");
                    }
                }
                Err(mpsc::RecvTimeoutError::Timeout) => {
                    fail_bridge(
                        &app,
                        &state,
                        "The Python bridge did not report ready within 60 seconds.",
                    );
                    return;
                }
                Err(mpsc::RecvTimeoutError::Disconnected) => {
                    fail_bridge(
                        &app,
                        &state,
                        "The Python bridge exited before it became ready. Check that FastAPI and uvicorn are installed in WINDOWS APPLICATION/windows/.venv.",
                    );
                    return;
                }
            }
        }
    });
}

/* ── Tauri commands ───────────────────────────────────────────────────── */

#[tauri::command]
fn bridge_status(state: State<'_, Arc<AppState>>) -> BridgeStatus {
    state.bridge.lock().unwrap().clone()
}

#[tauri::command]
fn restart_bridge(app: AppHandle, state: State<'_, Arc<AppState>>) {
    spawn_bridge(app, state.inner().clone());
}

#[tauri::command]
fn set_close_to_tray(state: State<'_, Arc<AppState>>, enabled: bool) {
    state.close_to_tray.store(enabled, Ordering::Relaxed);
}

/* ── window / tray ────────────────────────────────────────────────────── */

fn show_main(app: &AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.unminimize();
        let _ = window.show();
        let _ = window.set_focus();
    }
}

/// Keep the startup window inside the current monitor's work area.
///
/// Tauri sizes windows in logical pixels. On scaled displays (e.g. 125% /
/// 150%) the configured 1380×880 window can be larger than the physical
/// screen; Windows then clamps the frame while WebView2 keeps the original
/// logical viewport, leaving the right side of the UI unreachable. Clamping
/// explicitly before the page is used keeps the viewport and frame in sync.
fn fit_main_window(window: &tauri::WebviewWindow) {
    const PREFERRED_W: f64 = 1380.0;
    const PREFERRED_H: f64 = 880.0;
    let Ok(Some(monitor)) = window.current_monitor() else {
        return;
    };
    let scale = if monitor.scale_factor() > 0.0 {
        monitor.scale_factor()
    } else {
        1.0
    };
    let work = monitor.work_area();
    let max_w = (work.size.width as f64 / scale * 0.94).max(900.0);
    let max_h = (work.size.height as f64 / scale * 0.94).max(600.0);
    let width = PREFERRED_W.min(max_w);
    let height = PREFERRED_H.min(max_h);
    if width < PREFERRED_W || height < PREFERRED_H {
        let _ = window.set_size(tauri::LogicalSize::new(width, height));
        let _ = window.center();
    }
}

fn build_tray(app: &mut tauri::App) -> tauri::Result<()> {
    let show = MenuItemBuilder::with_id("show", "Show Maya").build(app)?;
    let new_chat = MenuItemBuilder::with_id("new-chat", "New chat").build(app)?;
    let quick_ask = MenuItemBuilder::with_id("quick-ask", "Quick Ask").build(app)?;
    let settings = MenuItemBuilder::with_id("settings", "Settings").build(app)?;
    let quit = MenuItemBuilder::with_id("quit", "Quit Maya").build(app)?;

    let menu = MenuBuilder::new(app)
        .item(&show)
        .item(&new_chat)
        .item(&quick_ask)
        .item(&settings)
        .separator()
        .item(&quit)
        .build()?;

    let mut builder = TrayIconBuilder::with_id("maya-tray")
        .tooltip("Maya AI")
        .menu(&menu)
        .show_menu_on_left_click(false)
        .on_menu_event(|app, event| match event.id().as_ref() {
            "show" => show_main(app),
            "new-chat" => {
                show_main(app);
                let _ = app.emit("navigate", "new-chat");
            }
            "quick-ask" => {
                show_main(app);
                let _ = app.emit("navigate", "quick-ask");
            }
            "settings" => {
                show_main(app);
                let _ = app.emit("navigate", "settings");
            }
            "quit" => app.exit(0),
            _ => {}
        })
        .on_tray_icon_event(|tray, event| {
            if let TrayIconEvent::Click {
                button: MouseButton::Left,
                button_state: MouseButtonState::Up,
                ..
            } = event
            {
                show_main(tray.app_handle());
            }
        });

    if let Some(icon) = app.default_window_icon() {
        builder = builder.icon(icon.clone());
    }
    builder.build(app)?;
    Ok(())
}

/* ── entry point ──────────────────────────────────────────────────────── */

pub fn run() {
    let state = Arc::new(AppState {
        bridge: Mutex::new(BridgeStatus::starting()),
        child: Mutex::new(None),
        close_to_tray: AtomicBool::new(true),
    });
    let setup_state = state.clone();

    let app = tauri::Builder::default()
        .manage(state.clone())
        .invoke_handler(tauri::generate_handler![
            bridge_status,
            restart_bridge,
            set_close_to_tray
        ])
        .setup(move |app| {
            build_tray(app)?;
            if let Some(window) = app.get_webview_window("main") {
                fit_main_window(&window);
            }
            let handle = app.handle().clone();
            spawn_bridge(handle, setup_state.clone());
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                let state = window.state::<Arc<AppState>>();
                if state.close_to_tray.load(Ordering::Relaxed) {
                    api.prevent_close();
                    let _ = window.hide();
                }
            }
        })
        .build(tauri::generate_context!())
        .expect("error while building Maya AI Desktop");

    app.run(move |app_handle, event| {
        if let RunEvent::Exit = event {
            let state = app_handle.state::<Arc<AppState>>();
            let child = state.child.lock().unwrap().take();
            if let Some(mut child) = child {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    });
}
