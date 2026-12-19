"""Maya AI CLI — command-only interface.

Usage:
    python -m custom.cli chat         — Start interactive chat
    python -m custom.cli config       — Show current settings
    python -m custom.cli wake         — Print wake response
    python -m custom.cli version      — Print version
    python -m custom.cli todo add     — Add a to-do item
    python -m custom.cli reminder set — Set a reminder

Or, with the package installed (``uv run maya ...``):
    uv run maya todo add "Task description"
"""

from importlib import metadata
from pathlib import Path
import json
import time

import click

from .config import load_settings
from .engine.bridge import bridge as engine_bridge
from .persona.loader import list_personas, load_persona
from .tools.assistant import (
    add_todo,
    complete_todo,
    list_reminders,
    list_todos,
    set_reminder,
)
from .tools.chat_history import ChatHistory
from .tools.knowledge import (
    index_documents,
    knowledge_search,
    load_index,
    save_index,
)
from .tools.monitor import (
    get_full_report,
    get_hardware_details,
    get_storage_details,
    check_thresholds,
    load_thresholds,
    MonitorAlert,
    monitor_loop,
)
from .tools.security import security as security_manager
from .tools.voice import (
    speak,
    listen,
    listen_mic,
    check_wake,
    wake_reply,
    voice_status,
)
from .tools import voice_clap
from .tools import media_control
from .tools import cleanup as cleanup_tool
from .tools import browser_control
from .tools import radio_control
from .tools import window_control
from .tools import checkin as checkin_tool
from .tools import focus as focus_tool
from .tools import ocr as ocr_tool
from .tools import memory_tools
from .tools import rag
from .tools import audit as audit_trail
from .tools import briefing as briefing_tool
from .tools import expenses
from .tools import habits as habits_tool
from .tools import birthdays as birthdays_tool
from .tools import clipboard as clipboard_tool
from .tools import shortcuts as shortcuts_tool
from .tools import disk_analyzer as disk_analyzer_tool
from .tools import battery_saver as battery_saver_tool
from .tools import network_monitor as network_monitor_tool
from .tools import file_organizer as file_organizer_tool
from .tools import weather as weather_tool
from .tools import notifications as notifications_tool
from .tools import emergency as emergency_tool
from .tools import password_vault as vault_tool
from .tools import clipboard_autoclear as clipboard_autoclear_tool
from .tools import doctor as doctor_tool
from .tools import jsonlog
from .tools import biometrics
from .tools import voice_stt


CONTEXT_SETTINGS = dict(help_option_names=["--help", "-h"])

#: ASCII stand-ins used when the console cannot encode emoji (Windows cp1252).
_ASCII_FALLBACKS = {
    "✅": "[x]",
    "❌": "[ ]",
    "🔔": "*",
    "❤️": "<3",
    "❤": "<3",
    "👋": "!",
}


def _echo(message: object = "", **kwargs: object) -> None:
    """click.echo() that never crashes on non-UTF-8 consoles.

    Windows pipes/terminals often use cp1252, so emoji (✅ ❌ 🔔) raise
    UnicodeEncodeError. Fall back to ASCII replacements instead of crashing.
    """
    text = str(message)
    try:
        click.echo(text, **kwargs)
    except UnicodeEncodeError:
        for symbol, replacement in _ASCII_FALLBACKS.items():
            text = text.replace(symbol, replacement)
        click.echo(text.encode("ascii", "replace").decode("ascii"), **kwargs)


LOCKED_MESSAGE = (
    "Maya is locked.\n"
    "Unlock with one of:\n"
    "  maya security unlock <pin>\n"
    "  maya security unlock --face\n"
    "  maya security unlock --voice"
)


def _asks_for_help(args: list[str]) -> bool:
    """True when -h/--help is used before any literal ``--`` separator."""
    before_separator = args[: args.index("--")] if "--" in args else args
    return any(arg in ("-h", "--help") for arg in before_separator)


class LockedGroup(click.Group):
    """Click group that refuses commands while the Maya session is locked.

    ``locked_allow`` lists the direct subcommands that remain available.
    Nested groups get their own instance, so an allowed group is checked
    again at its own level. Help always works and shows the command list.
    """

    def __init__(self, *args, locked_allow: tuple[str, ...] = (), **kwargs):
        super().__init__(*args, **kwargs)
        self.locked_allow = frozenset(locked_allow)

    def invoke(self, ctx: click.Context):
        args = [*ctx._protected_args, *ctx.args]
        if args and not _asks_for_help(args):
            security_manager.reload()
            if security_manager.is_session_locked() and args[0] not in self.locked_allow:
                raise click.ClickException(LOCKED_MESSAGE)
        return super().invoke(ctx)


@click.group(
    cls=LockedGroup,
    locked_allow=("security", "biometrics", "lock", "audit", "logs", "doctor", "version"),
    context_settings=CONTEXT_SETTINGS,
)
def main() -> None:
    """Maya AI — your local personal assistant."""
    pass


@main.command()
def config() -> None:
    """Show current Maya settings from settings.yaml."""
    settings = load_settings()
    _echo("Maya AI Settings:")
    _echo("=" * 40)
    for key, value in settings.items():
        _echo(f"  {key}: {value}")
    _echo("=" * 40)


@main.command()
def wake() -> None:
    """Print Maya's wake response."""
    _echo("Sollu da, enna venum?")


@main.command()
def version() -> None:
    """Print Maya version."""
    try:
        ver = metadata.version("maya-custom")
    except Exception:
        ver = "0.1.0"
    _echo(f"Maya AI version {ver}")


@main.command()
@click.argument("persona", required=False)
@click.option("--classic", is_flag=True, help="Use the raw engine chat (no intelligence layer).")
def chat(persona: str | None = None, classic: bool = False) -> None:
    """Start interactive chat with Maya.

    Usage: maya chat [persona] [--classic]
    Personas: girlfriend, english_teacher
    """
    security_manager.reload()
    if security_manager.is_session_locked():
        raise click.ClickException(LOCKED_MESSAGE)

    history = ChatHistory()

    # Optional CLI argument to start with a specific persona
    if persona:
        available = list_personas()
        if persona not in available:
            _echo(f"Unknown persona: {persona}")
            _echo(f"Available: {', '.join(available)}")
            return
        history.set_persona(persona)
        _echo(f"Persona switched to: {persona}")

    persona_name = history.persona
    persona_prompt = load_persona(persona_name) or ""
    available = list_personas()

    # Intelligence layer (MAYA INTELLIGENCE). Falls back to classic chat.
    bridge = None
    if not classic:
        from .intelligence_bridge import IntelligenceBridge

        candidate = IntelligenceBridge()
        if candidate.available:
            bridge = candidate
            bridge.set_persona(persona_prompt)
        else:
            _echo("Intelligence layer unavailable - using classic chat.")
            if candidate.init_error:
                _echo(f"  ({candidate.init_error})")
            candidate.close()

    if bridge is None:
        # Classic path: inject persona as system message
        if persona_prompt:
            history.set_system(persona_prompt)

    _echo("\n--- Maya AI Chat ---")
    _echo(f"Persona: {persona_name}")
    _echo(f"Available: {', '.join(available)}")
    _echo(f"Mode: {'classic' if bridge is None else 'intelligent'}")
    _echo("Commands: /quit, /clear, /persona <name>")
    _echo()

    # Watch laptop health in the background and speak up only on a problem.
    started_monitor = False
    if not monitor_loop.running:
        monitor_loop.on_alert = lambda alert: _echo(f"\n{alert}")
        monitor_loop.start()
        started_monitor = True

    try:
        while True:
            try:
                user_input = input("You> ").strip()
            except (EOFError, KeyboardInterrupt):
                _echo("\nGoodbye!")
                break

            if not user_input:
                continue

            cmd = user_input.lower()

            # Handle commands
            if cmd in ("/quit", "/exit", "/q"):
                _echo("Goodbye!")
                break
            elif cmd == "/clear":
                if bridge is not None:
                    bridge.clear()
                history.messages = []
                if persona_prompt:
                    history.set_system(persona_prompt)
                _echo("History cleared.")
                continue
            elif cmd.startswith("/persona"):
                parts = cmd.split(None, 1)
                if len(parts) == 2:
                    new_persona = parts[1].strip()
                    if new_persona in available:
                        new_prompt = load_persona(new_persona) or ""
                        history.set_persona(new_persona)
                        if new_prompt:
                            history.set_system(new_prompt)
                        if bridge is not None:
                            bridge.set_persona(new_prompt)
                        persona_name = new_persona
                        persona_prompt = new_prompt
                        _echo(f"Persona switched to: {persona_name}")
                    else:
                        _echo(f"Unknown persona: {new_persona}")
                        _echo(f"Available: {', '.join(available)}")
                else:
                    _echo(f"Current persona: {persona_name}")
                    _echo(f"Available: {', '.join(available)}")
                continue

            if bridge is not None:
                reply = bridge.chat(user_input)
                _echo(f"\nMaya: {reply}\n")
                continue

            # Classic path
            history.add_user(user_input)
            messages = history.get_messages()
            reply = engine_bridge.chat(messages)

            # Add assistant message (skip saving error replies)
            if not reply.startswith("[engine error]"):
                history.add_assistant(reply)

            _echo(f"\nMaya: {reply}\n")

            # Keep history manageable
            history.trim(keep=19)
    finally:
        if started_monitor:
            monitor_loop.stop()
        if bridge is not None:
            bridge.close()


@main.command()
@click.argument("prompt", nargs=-1, required=True)
@click.option("--persona", "persona_name", default=None, help="Persona to use for this reply.")
@click.option("--classic", is_flag=True, help="Use the raw engine chat (no intelligence layer).")
def ask(
    prompt: tuple[str, ...],
    persona_name: str | None = None,
    classic: bool = False,
) -> None:
    """Ask Maya one question and print the answer.

    Usage: maya ask "What is 17 * 24?"
    """
    security_manager.reload()
    if security_manager.is_session_locked():
        raise click.ClickException(LOCKED_MESSAGE)

    text = " ".join(prompt).strip()
    if not text:
        _echo('Usage: maya ask "your question"')
        return

    history = ChatHistory()
    selected = persona_name or history.persona
    persona_prompt = load_persona(selected) or ""

    def classic_reply() -> str:
        messages = []
        if persona_prompt:
            messages.append({"role": "system", "content": persona_prompt})
        messages.append({"role": "user", "content": text})
        return engine_bridge.chat(messages)

    if classic:
        _echo(classic_reply())
        return

    from .intelligence_bridge import IntelligenceBridge

    bridge = IntelligenceBridge()
    try:
        if not bridge.available:
            _echo(f"Intelligence layer unavailable ({bridge.init_error}). Using classic chat.")
            _echo(classic_reply())
            return
        if persona_prompt:
            bridge.set_persona(persona_prompt)
        _echo(bridge.chat(text))
    finally:
        bridge.close()


@main.group()
def todo() -> None:
    """To-do list management."""


@todo.command()
@click.argument("task", required=False)
def add(task: str | None = None) -> None:
    """Add a to-do item.

    Usage: maya todo add "Task description"
    """
    if not task:
        _echo('Usage: maya todo add "Task description"')
        return
    _echo(add_todo(task))


@todo.command(name="list")
def todo_list() -> None:
    """List all to-do items."""
    for i, t in enumerate(list_todos(), 1):
        status = "✅" if t["done"] else "❌"
        _echo(f"  {i}. {status} {t['task']}")


@todo.command()
@click.argument("index", type=int)
def complete(index: int) -> None:
    """Complete a to-do item by index (1-based)."""
    _echo(complete_todo(index))


@main.group()
def reminder() -> None:
    """Reminder management."""


@reminder.command(name="set")
@click.argument("time")
@click.argument("text")
def set_reminder_cmd(time: str, text: str) -> None:
    """Set a reminder.

    Usage: maya reminder set "09:00" "Drink water"
    """
    _echo(set_reminder(text, time))


@reminder.command(name="list")
def reminder_list() -> None:
    """List all reminders."""
    for r in list_reminders():
        _echo(f"  🔔 {r['time']}: {r['text']}")


@main.group()
def devices() -> None:
    """Multi-device connection management."""


@devices.command()
def status() -> None:
    """List connected and discoverable devices."""
    from .tools.devices import get_device_status_summary

    _echo(f"Device Status: {get_device_status_summary()}")


@devices.command(name="pair")
@click.argument("name")
@click.option(
    "--code", default=None,
    help="Shared code (16+ chars). Exposes the code in shell history; prefer --ask-code.",
)
@click.option("--ask-code", is_flag=True, help="Prompt for the code with hidden input.")
def devices_pair(name: str, code: str | None, ask_code: bool) -> None:
    """Pair a trusted device (stores only a salted code hash)."""
    from .tools.devices import pair_device

    if ask_code and code is not None:
        raise click.UsageError("Use either --code or --ask-code, not both.")
    if ask_code:
        code = click.prompt("Pairing code", hide_input=True, confirmation_prompt=True)
    result = pair_device(name, code)
    if not result["ok"]:
        raise click.ClickException(result["error"])
    _echo(f"Paired device: {result['name']} (id {result['id']})")
    if result.get("generated"):
        _echo(f"Pairing code (shown once, not stored): {result['code']}")
        _echo("Use the same code on the other device to import its bundles.")


@devices.command(name="list")
def devices_list() -> None:
    """List paired devices (never shows codes)."""
    from .tools.devices import list_paired_devices

    paired = list_paired_devices()
    if not paired:
        _echo("No paired devices. Use: maya devices pair <name>")
        return
    _echo("Paired devices:")
    for device in paired:
        last = (
            time.strftime("%Y-%m-%d %H:%M", time.localtime(device["last_sync"]))
            if device.get("last_sync")
            else "never"
        )
        _echo(f"  {device['name']}  id={device['id']}  last sync: {last}")


@devices.command(name="revoke")
@click.argument("name")
@click.option("--yes", is_flag=True, help="Skip the confirmation.")
def devices_revoke(name: str, yes: bool) -> None:
    """Remove a paired device; old bundles stop importing."""
    from .tools.devices import revoke_device

    if not yes:
        click.confirm(f"Revoke paired device '{name}'?", abort=True)
    result = revoke_device(name)
    if not result["ok"]:
        raise click.ClickException(result["error"])
    _echo(f"Revoked device: {result['name']}")


@devices.command(name="export")
@click.argument("name")
@click.option(
    "--source", "sources", multiple=True, required=True,
    type=click.Path(exists=True), help="File or folder to include (repeatable).",
)
@click.option("--out", "out_path", required=True, type=click.Path(), help="Bundle file to write.")
@click.option("--code", default=None, help="Pairing code (prompted when omitted).")
@click.option(
    "--allow-sensitive", is_flag=True,
    help="Allow .env / security stores / DEVARAJ (dangerous).",
)
def devices_export(
    name: str, sources, out_path: str, code: str | None, allow_sensitive: bool
) -> None:
    """Write an HMAC-signed bundle for a paired device."""
    from .tools.devices import export_bundle

    if code is None:
        code = click.prompt("Pairing code", hide_input=True)
    result = export_bundle(
        name, code, list(sources), out_path, allow_sensitive=allow_sensitive
    )
    if not result["ok"]:
        raise click.ClickException(result["error"])
    size = result["bytes"] / 1024
    audit_trail.record(
        "devices.export",
        detail=f"device={result['device']} files={result['files']} bytes={result['bytes']}",
    )
    _echo(f"Bundle written: {result['out']}")
    _echo(f"  device: {result['device']}  files: {result['files']}  size: {size:.1f} KB")
    _echo("  Note: signed, not encrypted. Transfer it over a trusted path.")


@devices.command(name="import")
@click.argument("bundle_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--dest", "dest_dir", required=True, type=click.Path(), help="Folder to extract into.")
@click.option("--code", default=None, help="Pairing code (prompted when omitted).")
@click.option("--overwrite", is_flag=True, help="Replace files that already exist.")
def devices_import(
    bundle_path: str, dest_dir: str, code: str | None, overwrite: bool
) -> None:
    """Verify a signed bundle and extract it (explicit destination only)."""
    from .tools.devices import import_bundle

    if code is None:
        code = click.prompt("Pairing code", hide_input=True)
    result = import_bundle(bundle_path, dest_dir, code, overwrite=overwrite)
    if not result["ok"]:
        raise click.ClickException(result["error"])
    size = result["bytes"] / 1024
    audit_trail.record(
        "devices.import",
        detail=f"device={result['device']} files={result['files']} bytes={result['bytes']} overwrite={overwrite}",
    )
    _echo(f"Imported {result['files']} file(s) into {result['dest']} ({size:.1f} KB)")
    _echo(f"  from paired device: {result['device']}")


@devices.command(name="send")
@click.argument("bundle_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--host", required=True, help="Receiver IP address.")
@click.option("--port", default=8765, show_default=True, type=int, help="Receiver port.")
@click.option("--timeout", default=60.0, show_default=True, type=float, help="Network timeout (s).")
def devices_send(bundle_path: str, host: str, port: int, timeout: float) -> None:
    """Send a signed bundle over the LAN (Wi-Fi/USB-tether/BT-PAN)."""
    from .tools.transport import send_bundle

    result = send_bundle(bundle_path, host, port=port, timeout=timeout)
    if not result.get("ok"):
        raise click.ClickException(result.get("error", "send failed"))
    _echo(f"Sent {result.get('bytes', 0)} bytes to {host}:{port}")


@devices.command(name="receive")
@click.option("--out", "dest_dir", required=True, type=click.Path(), help="Folder to extract into.")
@click.option("--host", default="0.0.0.0", show_default=True, help="Bind address.")
@click.option("--port", default=8765, show_default=True, type=int, help="Listen port.")
@click.option("--timeout", default=120.0, show_default=True, type=float, help="Wait timeout (s).")
@click.option("--allow-public", is_flag=True, help="Accept non-private (public) clients.")
def devices_receive(
    dest_dir: str, host: str, port: int, timeout: float, allow_public: bool
) -> None:
    """Receive one signed bundle over the LAN and import it."""
    from .tools.transport import receive_once

    code = click.prompt("Pairing code", hide_input=True)
    _echo(f"Listening on {host}:{port} for up to {int(timeout)}s...")
    result = receive_once(
        code, dest_dir, host=host, port=port, timeout=timeout, allow_public=allow_public
    )
    if not result.get("ok"):
        raise click.ClickException(result.get("error", "receive failed"))
    size = int(result.get("bytes", 0)) / 1024
    _echo(f"Imported {result.get('files', 0)} file(s) into {result.get('dest')} ({size:.1f} KB)")
    _echo(f"  from paired device: {result.get('device')}")


@devices.command()
def android() -> None:
    """Check Android device connection status."""
    from .tools.devices import check_adb_available, get_connected_androids

    adb_available = check_adb_available()
    androids = get_connected_androids()

    _echo(f"ADB Available: {'Yes' if adb_available else 'No'}")

    if androids:
        for device in androids:
            if isinstance(device, dict):
                serial = device.get("serial", "unknown")
                device_status = device.get("status", "unknown")
                _echo(f"Android [{serial}]: {device_status}")
            else:
                _echo(device)
    else:
        _echo("No Android devices connected.")


@devices.command()
@click.argument("ssid", required=False, default="")
@click.argument("password", required=False, default="")
def wifi(ssid: str, password: str) -> None:
    """Test Wi-Fi connection.

    Usage: maya devices wifi "MyNetwork" "password123"
    """
    from .tools.devices import test_wifi_connection, validate_wifi_credentials

    if not ssid or not password:
        _echo('Usage: maya devices wifi "SSID" "PASSWORD"')
        _echo("Or run without args to see available networks (limited).")
        return

    # Validate credentials
    validated = validate_wifi_credentials(ssid, password)
    _echo(f"SSID: {validated['ssid']}")
    masked = "*" * len(validated["password"]) if validated["password"] else "(none)"
    _echo(f"Password: {masked}")
    _echo(f"Credentials valid: {validated['valid']}")

    # Test connection
    if validated["valid"]:
        result = test_wifi_connection(ssid, password)
        if result["success"]:
            _echo(f"✅ Wi-Fi connected: {ssid}")
        else:
            error = result.get("error", "unknown error")
            _echo(f"❌ Wi-Fi connection failed: {error}")
    else:
        _echo("❌ Please provide both SSID and password.")


@devices.command()
@click.argument("source")
@click.argument("dest")
@click.argument("remote", required=False, default="")
def sync(source: str, dest: str, remote: str) -> None:
    """Sync files between devices.

    Usage: maya devices sync "local_file.txt" "remote_file.txt" [remote_host]
    """
    from .tools.devices import sync_file_between_devices

    # Remote host provided -> remote sync; otherwise local copy.
    result = sync_file_between_devices(source, dest, remote)

    _echo(f"Sync type: {result.get('sync_type', 'unknown')}")
    _echo(f"Status: {result.get('status', 'unknown')}")
    if "note" in result:
        _echo(f"Note: {result['note']}")
    if "error" in result:
        _echo(f"Error: {result['error']}")


@devices.command()
def remote() -> None:
    """Check remote access status."""
    from .tools.devices import check_remote_access_allowed

    remote_status = check_remote_access_allowed()
    if remote_status["remote_access"]:
        _echo(f"Remote access enabled: {remote_status['note']}")
    else:
        _echo(f"❌ Remote access disabled: {remote_status['note']}")
        _echo("   Configure SSH or OpenJarvis settings to enable.")


@main.group()
def monitor() -> None:
    """System monitoring: status, thresholds, background loop."""


@monitor.command(name="status")
def monitor_status() -> None:
    """Show full system status report."""
    _echo(get_full_report())


@monitor.command(name="alerts")
def monitor_alerts() -> None:
    """Check current threshold breaches and show alerts."""
    thresholds = load_thresholds()
    alerts = check_thresholds(thresholds)
    if not alerts:
        _echo("All systems normal. No alerts.")
        return
    _echo(f"Threshold Alerts ({len(alerts)}):")
    for a in alerts:
        _echo(f"  {a}")


@monitor.command(name="thresholds")
def monitor_thresholds() -> None:
    """Show current monitor thresholds."""
    thresholds = load_thresholds()
    _echo("Monitor Thresholds:")
    for key, value in thresholds.items():
        _echo(f"  {key}: {value}")


@monitor.command(name="hardware")
def monitor_hardware() -> None:
    """Show laptop hardware details."""
    for key, value in get_hardware_details().items():
        if isinstance(value, list):
            value = ", ".join(str(item) for item in value)
        _echo(f"  {key}: {value}")


@monitor.command(name="storage")
def monitor_storage() -> None:
    """Show drive space and physical disk health."""
    storage = get_storage_details()
    for disk in storage["drives"]:
        _echo(
            f"  {disk['mount']}: {disk['used_gb']} GB / {disk['total_gb']} GB "
            f"({disk['percent']}%, {disk['free_gb']} GB free)"
        )
    for disk in storage["physical_disks"]:
        _echo(
            f"  {disk['name']} ({disk['type']}, {disk['size_gb']} GB): "
            f"{disk['health']}"
        )
    if not storage["drives"] and not storage["physical_disks"]:
        _echo("  no storage info")


@monitor.command(name="bigfiles")
@click.argument("path", required=False, default=None)
@click.option(
    "--min-mb",
    default=disk_analyzer_tool.DEFAULT_MIN_MB,
    show_default=True,
    type=float,
    help="Only show files at least this many MB.",
)
@click.option(
    "--top",
    default=disk_analyzer_tool.DEFAULT_TOP,
    show_default=True,
    type=int,
    help="How many results to show.",
)
@click.option("--folders", is_flag=True, help="Show top-level folder totals instead of large files.")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable output.")
def monitor_bigfiles(
    path: str | None,
    min_mb: float,
    top: int,
    folders: bool,
    as_json: bool,
) -> None:
    """Find large files or top-level folder sizes (read-only, never deletes)."""
    try:
        if folders:
            data = disk_analyzer_tool.scan_folder_totals(path, top=top)
        else:
            data = disk_analyzer_tool.scan_large_files(path, min_mb=min_mb, top=top)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    if as_json:
        _echo(json.dumps(data, indent=2, ensure_ascii=False))
        return
    root_path = Path(data["root"])
    if root_path.parent == root_path:
        _echo("Note: scanning a whole drive can take a while.")
    if folders:
        _echo(f"Folder totals in {data['root']}:")
        if not data["folders"]:
            _echo("  (no subfolders)")
        for item in data["folders"]:
            _echo(f"  {item['size']:>10}  {item['files']} file(s)  {item['name']}")
        _echo(f"Loose files: {data['loose_files']} ({data['loose_size']})")
        _echo(f"Total: {data['total_files']} file(s), {data['total_size']}")
        if data["errors"]:
            _echo(f"Skipped {data['errors']} unreadable item(s).")
        return
    _echo(f"Large files in {data['root']} (>= {data['min_mb']:g} MB):")
    if not data["matches"]:
        _echo(f"  (none; scanned {data['scanned_files']} files)")
    else:
        for item in data["matches"]:
            _echo(f"  {item['size']:>10}  {item['path']}")
        if data["match_count"] > data["shown"]:
            _echo(f"  ... {data['match_count'] - data['shown']} more")
        _echo(
            f"Matched {data['match_count']} file(s), total "
            f"{cleanup_tool.format_size(data['matched_bytes'])}"
        )
    if data["errors"]:
        _echo(f"Skipped {data['errors']} unreadable item(s).")


@monitor.command(name="network")
@click.option("--sample", default=2.0, show_default=True, type=float, help="Seconds to sample current rates.")
@click.option(
    "--speedtest",
    is_flag=True,
    help="Run a ~5 MB download speed test (asks permission; uses internet).",
)
@click.option("--json", "as_json", is_flag=True, help="Machine-readable output.")
def monitor_network(sample: float, speedtest: bool, as_json: bool) -> None:
    """Show network rates/totals (local); optional speed test uses internet."""
    try:
        report = network_monitor_tool.network_report(sample)
    except ValueError as exc:
        raise click.ClickException(str(exc))
    speed = network_monitor_tool.speed_test() if speedtest else None
    if as_json:
        payload = report if speed is None else {"report": report, "speedtest": speed}
        _echo(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    if "error" in report:
        _echo(f"Network monitor error: {report['error']}")
    else:
        _echo("Network monitor (local only):")
        _echo(f"  Download now: {report['down_kbps']} KB/s")
        _echo(f"  Upload now: {report['up_kbps']} KB/s")
        _echo(
            f"  Since boot: sent {report['sent']}, received {report['received']} "
            f"(total {report['total']})"
        )
        interfaces = report.get("interfaces") or []
        if interfaces:
            names = ", ".join(
                f"{item['name']}"
                + (f" ({item['speed_mbps']} Mbps)" if item.get("speed_mbps") else "")
                for item in interfaces
            )
            _echo(f"  Active interfaces: {names}")
        else:
            _echo("  Active interfaces: none detected")
    if speed is not None:
        if speed.get("cancelled"):
            _echo("Speed test: Cancelled.")
        elif not speed.get("ok"):
            _echo(f"Speed test: {speed.get('error', 'failed')}")
        else:
            _echo(
                f"Speed test: {speed['mbps']} Mbps download "
                f"({speed['megabytes']} MB in {speed['seconds']} s)"
            )


@monitor.command(name="start")
def monitor_start() -> None:
    """Start the background monitor loop (prints alerts as they fire)."""

    def _on_alert(alert: MonitorAlert) -> None:
        _echo(str(alert))

    monitor_loop.on_alert = _on_alert
    monitor_loop.start()
    _echo(f"Monitor loop started (interval: {monitor_loop.interval}s).")
    _echo("Press Ctrl+C to stop.")
    try:
        while monitor_loop.running:
            time.sleep(1)
    except KeyboardInterrupt:
        monitor_loop.stop()
        _echo("Monitor loop stopped.")


@monitor.command(name="stop")
def monitor_stop() -> None:
    """Stop the background monitor loop."""
    monitor_loop.stop()
    _echo("Monitor loop stopped.")


@main.group()
def battery() -> None:
    """Battery: status, saver tips, and Windows power plan switch."""


@battery.command(name="status")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable output.")
def battery_status(as_json: bool) -> None:
    """Show battery level, charging state, time left and power plan."""
    report = battery_saver_tool.battery_report()
    if as_json:
        _echo(json.dumps(report, indent=2, ensure_ascii=False))
        return
    suffix = ""
    if report["charging"] is True:
        suffix = " (charging)"
    elif report["charging"] is False:
        suffix = " (on battery)"
    _echo(f"Battery: {report['percentage_text']}{suffix}")
    if report.get("time_left"):
        _echo(f"Time left: {report['time_left']}")
    scheme = report.get("power_scheme")
    _echo(f"Power plan: {scheme['name'] if scheme else 'unknown'}")
    if report.get("note") and report.get("percentage") is None:
        _echo(f"Note: {report['note']}")


@battery.command(name="tips")
def battery_tips() -> None:
    """Show battery saving tips based on the current charge."""
    report = battery_saver_tool.battery_report()
    _echo("Battery tips:")
    for line in battery_saver_tool.battery_tips(report):
        _echo(f"- {line}")


@battery.command(name="saver")
@click.argument("state", type=click.Choice(["on", "off"]))
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def battery_saver(state: str, yes: bool) -> None:
    """Switch the Windows power plan (Power saver on / Balanced off)."""
    label = "Power saver" if state == "on" else "Balanced"
    if not yes and not click.confirm(
        f"Switch Windows power plan to {label}?", default=False
    ):
        _echo("Cancelled.")
        return
    result = battery_saver_tool.set_power_scheme(state, ask_permission=False)
    if result.get("cancelled"):
        _echo("Cancelled.")
        return
    if not result.get("ok"):
        raise click.ClickException(result.get("error") or "could not change power plan")
    _echo(result.get("message") or f"Power plan set to {label}.")


@main.group()
def media() -> None:
    """Media control: play/pause, next, previous, stop, mute."""


@media.command(name="play")
def media_play() -> None:
    """Play or pause the current media."""
    _echo(media_control.send_media_key("play_pause"))


@media.command(name="pause")
def media_pause() -> None:
    """Pause the current media."""
    _echo(media_control.send_media_key("play_pause"))


@media.command(name="next")
def media_next() -> None:
    """Next track / video."""
    _echo(media_control.send_media_key("next"))


@media.command(name="prev")
def media_prev() -> None:
    """Previous track / video."""
    _echo(media_control.send_media_key("prev"))


@media.command(name="stop")
def media_stop() -> None:
    """Stop the current media."""
    _echo(media_control.send_media_key("stop"))


@media.command(name="mute")
def media_mute() -> None:
    """Toggle system mute."""
    _echo(media_control.mute_toggle())


@main.group()
def cleanup() -> None:
    """PC cleanup: scan junk files, then delete after confirmation."""


def _print_cleanup_report(report: dict) -> None:
    _echo(f"Junk files (older than {report['min_age_hours']:.0f}h):")
    for name, info in report["categories"].items():
        if not info["exists"]:
            _echo(f"  {name}: not found")
            continue
        _echo(
            f"  {name}: {info['files']} files, "
            f"{cleanup_tool.format_size(info['bytes'])}"
        )
    _echo(
        f"Total: {report['total_files']} files, "
        f"{cleanup_tool.format_size(report['total_bytes'])}"
    )


@cleanup.command(name="scan")
@click.option("--category", "categories", multiple=True, help="Limit to a category (repeatable).")
def cleanup_scan(categories: tuple) -> None:
    """Scan junk folders and show reclaimable space (read-only)."""
    report = cleanup_tool.scan_junk(categories=categories or None)
    _print_cleanup_report(report)


@cleanup.command(name="delete")
@click.option("--category", "categories", multiple=True, help="Limit to a category (repeatable).")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt (the list is still printed).")
def cleanup_delete(categories: tuple, yes: bool) -> None:
    """Delete old junk files after listing them and confirming."""
    wanted = categories or None
    report = cleanup_tool.scan_junk(categories=wanted)
    _print_cleanup_report(report)
    if report["total_files"] == 0:
        _echo("Nothing to delete.")
        return
    if not yes:
        if not click.confirm("Delete these files?", default=False):
            _echo("Cancelled.")
            return
    result = cleanup_tool.delete_junk(categories=wanted)
    _echo(
        f"Deleted {result['deleted_files']} files, "
        f"freed {cleanup_tool.format_size(result['freed_bytes'])}"
    )
    if result["errors"]:
        _echo(f"Skipped {result['errors']} files (locked / permission).")


@main.group()
def organize() -> None:
    """Smart file organizer: plan (dry-run), apply, undo, last."""


def _print_organize_plan(plan: dict) -> None:
    _echo(f"Organize plan for {plan['folder']}:")
    if not plan["moves"]:
        _echo("  Nothing to organize.")
    for item in plan["moves"][:50]:
        _echo(f"  {item['category']:<10} {item['name']}")
    if plan["total_files"] > 50:
        _echo(f"  ... {plan['total_files'] - 50} more")
    if plan["counts"]:
        summary = ", ".join(f"{name}={count}" for name, count in plan["counts"].items())
        _echo(
            f"Total: {plan['total_files']} file(s), "
            f"{cleanup_tool.format_size(plan['total_bytes'])} ({summary})"
        )
    if plan["skipped"]:
        skipped = ", ".join(f"{reason}={count}" for reason, count in plan["skipped"].items())
        _echo(f"Skipped: {skipped}")


@organize.command(name="plan")
@click.argument("folder")
def organize_plan(folder: str) -> None:
    """Show what would move where (dry-run, changes nothing)."""
    try:
        plan = file_organizer_tool.build_organize_plan(folder)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    _print_organize_plan(plan)


@organize.command(name="apply")
@click.argument("folder")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def organize_apply(folder: str, yes: bool) -> None:
    """Move top-level files into category folders after confirmation."""
    try:
        plan = file_organizer_tool.build_organize_plan(folder)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    _print_organize_plan(plan)
    if plan["total_files"] == 0:
        _echo("Nothing to organize.")
        return
    if not yes and not click.confirm(
        f"Move {plan['total_files']} file(s) into category folders?", default=False
    ):
        _echo("Cancelled.")
        return
    result = file_organizer_tool.apply_organize_plan(folder)
    _echo(
        f"Moved {result['count']} file(s) "
        f"({cleanup_tool.format_size(result['total_bytes'])}) into category folders."
    )
    if result["failed"]:
        _echo(f"Failed: {len(result['failed'])} file(s)")
        for item in result["failed"][:5]:
            _echo(f"  {item['src']}: {item['error']}")
    if not result["undo_saved"]:
        _echo("Warning: the undo log could not be saved.")


@organize.command(name="undo")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def organize_undo(yes: bool) -> None:
    """Reverse the most recent organize run where safe."""
    run = file_organizer_tool.last_organize_run()
    if run is None:
        _echo("No organize run to undo.")
        return
    _echo(
        f"Last run {run['id']} ({run['applied_at']}) moved "
        f"{len(run['moved'])} file(s) in {run['folder']}."
    )
    if not yes and not click.confirm("Undo this organize run?", default=False):
        _echo("Cancelled.")
        return
    result = file_organizer_tool.undo_last_organize()
    if not result.get("ok"):
        _echo(result.get("error") or "Could not undo the last run.")
        return
    _echo(f"Restored {result['count']} file(s).")
    if result["skipped_count"]:
        _echo(f"Skipped {result['skipped_count']} file(s):")
        for item in result["skipped"][:5]:
            _echo(f"  {item['src']}: {item['reason']}")
        if result["remaining"]:
            _echo(f"{result['remaining']} item(s) remain in the undo log.")
    if not result["undo_saved"]:
        _echo("Warning: the undo log could not be updated.")


@organize.command(name="last")
def organize_last() -> None:
    """Show the most recent organize run and its moves."""
    run = file_organizer_tool.last_organize_run()
    if run is None:
        _echo("No organize runs recorded.")
        return
    _echo(f"Last organize run: {run['id']} ({run['applied_at']})")
    _echo(f"Folder: {run['folder']}")
    _echo(f"Moved: {len(run['moved'])} file(s)")
    for item in run["moved"][:20]:
        _echo(f"  {Path(item['src']).name} -> {item['dest']}")
    if len(run["moved"]) > 20:
        _echo(f"  ... {len(run['moved']) - 20} more")


@main.group()
def web() -> None:
    """Browser: open a URL, search the web, fetch page text."""


@web.command(name="open")
@click.argument("url")
def web_open(url: str) -> None:
    """Open a URL in the default browser (asks permission)."""
    _echo(browser_control.open_url(url))


@web.command(name="search")
@click.argument("query", nargs=-1, required=True)
def web_search(query: tuple) -> None:
    """Search the web in the default browser (asks permission)."""
    _echo(browser_control.search_web(" ".join(query)))


@web.command(name="fetch")
@click.argument("url")
def web_fetch(url: str) -> None:
    """Fetch a page and print its text (read-only, no permission)."""
    _echo(browser_control.fetch_page(url))


@web.command(name="fill")
@click.argument("url")
@click.option(
    "--field",
    "fields",
    multiple=True,
    help="Field TARGET=VALUE (repeatable). TARGET is a label, placeholder, name/id, CSS or css=/xpath=/name=/id=/label= selector.",
)
@click.option(
    "--fields-json",
    "fields_json",
    default=None,
    help="JSON object {target: value} (or [[target, value], ...]); use this when a target itself contains '='.",
)
@click.option("--click", "clicks", multiple=True, help="Button/link/selector to click after filling (repeatable).")
@click.option("--submit", is_flag=True, help="Click the form's submit button after filling.")
@click.option("--screenshot", "screenshot", default=None, help="Save a full-page screenshot to this path.")
@click.option("--headless", is_flag=True, help="Run the browser invisibly (default: visible window).")
@click.option("--keep-open", is_flag=True, help="Keep the visible browser open until Enter is pressed.")
@click.option("--wait-ms", default=0, show_default=True, type=int, help="Extra wait after actions (ms).")
@click.option("--timeout-ms", default=30000, show_default=True, type=int, help="Action timeout (ms).")
@click.option(
    "--browser",
    type=click.Choice(["auto", "edge", "chrome", "chromium"]),
    default="auto",
    show_default=True,
    help="Browser to drive with Playwright.",
)
@click.option("--profile-dir", default=None, help="Optional persistent browser profile folder (reuses logins).")
def web_fill(
    url: str,
    fields: tuple,
    fields_json: str | None,
    clicks: tuple,
    submit: bool,
    screenshot: str | None,
    headless: bool,
    keep_open: bool,
    wait_ms: int,
    timeout_ms: int,
    browser: str,
    profile_dir: str | None,
) -> None:
    """Open a URL, fill form fields, optionally click/submit (asks permission)."""
    parsed_fields: list[tuple[str, str]] = []
    if fields_json:
        try:
            data = json.loads(fields_json)
        except ValueError as exc:
            raise click.ClickException(f"--fields-json is not valid JSON: {exc}") from exc
        if isinstance(data, dict):
            raw_items = list(data.items())
        elif isinstance(data, list) and all(
            isinstance(item, (list, tuple)) and len(item) == 2 for item in data
        ):
            raw_items = list(data)
        else:
            raise click.ClickException(
                "--fields-json must be a JSON object or a list of [target, value] pairs."
            )
        for target, value in raw_items:
            target_text = str(target).strip()
            if not target_text:
                raise click.ClickException("--fields-json has an empty target.")
            parsed_fields.append((target_text, str(value)))
    for item in fields:
        if "=" not in item:
            raise click.ClickException(f"--field must be TARGET=VALUE, got: {item!r}")
        target, value = item.split("=", 1)
        target = target.strip()
        if not target:
            raise click.ClickException(f"--field target is empty: {item!r}")
        parsed_fields.append((target, value))
    result = browser_control.fill_form(
        url,
        fields=parsed_fields,
        clicks=list(clicks),
        submit=submit,
        screenshot=screenshot,
        headless=headless,
        keep_open=keep_open,
        browser=browser,
        timeout_ms=timeout_ms,
        wait_ms=wait_ms,
        profile_dir=profile_dir,
    )
    if result.get("cancelled"):
        _echo("Cancelled")
        return
    if not result.get("ok"):
        raise click.ClickException(str(result.get("error") or "Browser action failed"))
    _echo(f"Opened: {result['url']}")
    if result["filled"]:
        filled = ", ".join(
            f"{item['target']} ({item['status']})" for item in result["filled"]
        )
        _echo(f"Filled: {filled}")
    if result["clicked"]:
        _echo("Clicked: " + ", ".join(result["clicked"]))
    if result["screenshot"]:
        _echo(f"Screenshot: {result['screenshot']}")


@main.group()
def ocr() -> None:
    """Read text from images using built-in Windows OCR (offline)."""


@ocr.command(name="languages")
def ocr_languages() -> None:
    """List languages installed for Windows OCR."""
    try:
        languages = ocr_tool.available_languages()
    except ocr_tool.OcrError as exc:
        raise click.ClickException(str(exc)) from exc
    if not languages:
        _echo("No Windows OCR languages installed.")
        return
    _echo("Windows OCR languages: " + ", ".join(languages))


@ocr.command(name="read")
@click.argument("image", type=click.Path(exists=True, dir_okay=False, path_type=str))
@click.option(
    "--lang",
    "language",
    default=None,
    help="OCR language tag (for example en-US or ta-IN).",
)
@click.option("--json", "as_json", is_flag=True, help="Print the full result as JSON.")
def ocr_read(image: str, language: str | None, as_json: bool) -> None:
    """Extract text from an image file (PNG/JPEG/BMP/TIFF/GIF)."""
    try:
        result = ocr_tool.ocr_image(image, language=language)
    except ocr_tool.OcrError as exc:
        raise click.ClickException(str(exc)) from exc
    if as_json:
        _echo(json.dumps(result, indent=2, ensure_ascii=False))
        return
    if not result["text"]:
        _echo("(no text found)")
        return
    _echo(result["text"])


@main.group()
def radios() -> None:
    """Wi-Fi / Bluetooth / airplane / location switches."""


@radios.command(name="status")
def radios_status() -> None:
    """Show Wi-Fi, Bluetooth, airplane and location state."""
    status = radio_control.radio_status()
    wifi = status["wifi"]
    _echo(
        f"  wifi: adapter={wifi['adapter'] or '?'} state={wifi['adapter_state']} "
        f"ssid={wifi['ssid'] or '-'} connected={wifi['connected']}"
    )
    bt = status["bluetooth"]
    _echo(f"  bluetooth: enabled={bt['enabled']} adapter={bt['adapter'] or '-'}")
    _echo(f"  airplane_mode: {status['airplane_mode']}")
    _echo(f"  location: {status['location']}")
    _echo(f"  admin: {status['admin']}")


@radios.command(name="wifi")
@click.argument("state", type=click.Choice(["on", "off"]))
def radios_wifi(state: str) -> None:
    """Turn Wi-Fi on/off (asks permission)."""
    _echo(radio_control.set_wifi(state == "on"))


@radios.command(name="bluetooth")
@click.argument("state", type=click.Choice(["on", "off"]))
def radios_bluetooth(state: str) -> None:
    """Turn Bluetooth on/off (asks permission)."""
    _echo(radio_control.set_bluetooth(state == "on"))


@radios.command(name="airplane")
@click.argument("state", type=click.Choice(["on", "off"]))
def radios_airplane(state: str) -> None:
    """Turn airplane mode on/off (asks permission)."""
    _echo(radio_control.set_airplane(state == "on"))


@radios.command(name="location")
@click.argument("state", type=click.Choice(["on", "off"]))
def radios_location(state: str) -> None:
    """Allow/deny location access (asks permission)."""
    _echo(radio_control.set_location(state == "on"))


@main.group()
def youtube() -> None:
    """YouTube: open, search, play, pause, seek, close."""


@youtube.command(name="open")
def youtube_open() -> None:
    """Open YouTube in the browser (asks permission)."""
    _echo(browser_control.open_url("https://www.youtube.com"))


@youtube.command(name="search")
@click.argument("query", nargs=-1, required=True)
def youtube_search(query: tuple) -> None:
    """Search YouTube (asks permission)."""
    import urllib.parse

    url = (
        "https://www.youtube.com/results?search_query="
        + urllib.parse.quote(" ".join(query))
    )
    _echo(browser_control.open_url(url))


@youtube.command(name="play")
def youtube_play() -> None:
    """Play/pause (standard media key)."""
    _echo(media_control.send_media_key("play_pause"))


@youtube.command(name="pause")
def youtube_pause() -> None:
    """Pause (standard media key)."""
    _echo(media_control.send_media_key("play_pause"))


@youtube.command(name="seek")
@click.argument("seconds", type=int)
def youtube_seek(seconds: int) -> None:
    """Seek by seconds (+forward, -back) in the YouTube window."""
    focused = window_control.focus_window("YouTube")
    if focused == "Cancelled":
        _echo("Cancelled")
        return
    presses = max(1, round(abs(seconds) / 5))
    direction = "right" if seconds >= 0 else "left"
    _echo(media_control.send_arrow_key(direction, presses))


@youtube.command(name="close")
def youtube_close() -> None:
    """Close the YouTube browser window (asks permission)."""
    _echo(window_control.close_window("YouTube"))


@main.group()
def checkin() -> None:
    """Quick personal check-in: mood, energy, note (offline)."""


@checkin.command(name="add")
@click.option("--mood", prompt="Mood")
@click.option("--energy", type=click.IntRange(1, 5), prompt="Energy (1-5)")
@click.option("--note", default="", help="Optional note.")
def checkin_add(mood: str, energy: int, note: str) -> None:
    """Record how you feel right now."""
    entry = checkin_tool.add_checkin(mood, energy, note)
    _echo(
        f"Saved: {entry['time']} mood={entry['mood']} energy={entry['energy']}"
    )


@checkin.command(name="list")
@click.option("--limit", type=int, default=10, help="How many recent entries.")
def checkin_list(limit: int) -> None:
    """Show recent check-ins."""
    items = checkin_tool.list_checkins(limit)
    if not items:
        _echo("No check-ins yet.")
        return
    for item in items:
        note = f" - {item['note']}" if item.get("note") else ""
        _echo(f"  {item['time']}  {item['mood']}  energy={item['energy']}{note}")


@checkin.command(name="summary")
def checkin_summary() -> None:
    """Mood counts and average energy."""
    summary = checkin_tool.checkin_summary()
    _echo(f"  check-ins: {summary['count']}")
    _echo(f"  avg energy: {summary['avg_energy']}")
    if summary["moods"]:
        moods = ", ".join(f"{key}={value}" for key, value in sorted(summary["moods"].items()))
        _echo(f"  moods: {moods}")


@main.group()
def focus() -> None:
    """Focus sessions: start, status, stop, stats."""


@focus.command(name="start")
@click.argument("minutes", type=int, default=25)
@click.option("--label", default="", help="What you are focusing on.")
def focus_start(minutes: int, label: str) -> None:
    """Start a focus session (default 25 min)."""
    result = focus_tool.start_focus(minutes, label)
    if "error" in result:
        _echo(f"{result['error']} (started {result['active'].get('started', '?')})")
        return
    label_text = f" - {result['label']}" if result["label"] else ""
    _echo(f"Focus started: {result['minutes']} min{label_text}")


@focus.command(name="status")
def focus_status() -> None:
    """Show the running session."""
    status = focus_tool.focus_status()
    if not status["running"]:
        _echo("No focus session running.")
        return
    state = (
        "EXPIRED - take a break"
        if status["expired"]
        else f"{status['remaining_minutes']} min remaining"
    )
    _echo(
        f"  {status['label'] or 'focus'}: {state} "
        f"(elapsed {status['elapsed_minutes']} min)"
    )


@focus.command(name="stop")
def focus_stop() -> None:
    """Stop the session and save it."""
    result = focus_tool.stop_focus()
    if "error" in result:
        _echo(result["error"])
        return
    _echo(f"Focus stopped: {result['elapsed_minutes']} min logged")


@focus.command(name="stats")
def focus_stats() -> None:
    """Show focus totals."""
    stats = focus_tool.focus_stats()
    _echo(f"  sessions: {stats['sessions']}")
    _echo(f"  today: {stats['today_minutes']} min")
    _echo(f"  total: {stats['total_minutes']} min")


@main.group()
def memory() -> None:
    """View, edit, delete and export Maya's offline memory."""


@memory.command(name="list")
@click.option("--limit", type=int, default=20, help="How many recent messages.")
def memory_list(limit: int) -> None:
    """Show recent remembered messages with indexes."""
    items = memory_tools.list_memory(limit)
    if not items:
        _echo("Memory is empty.")
        return
    for item in items:
        _echo(f"  [{item['index']}] {item['role']}: {item['preview']}")


@memory.command(name="show")
@click.argument("index", type=int)
def memory_show(index: int) -> None:
    """Show one remembered message in full."""
    item = memory_tools.get_memory(index)
    if item is None:
        _echo(f"No message at index {index}.")
        return
    _echo(f"[{item['index']}] {item['role']}:")
    _echo(item["content"])


@memory.command(name="edit")
@click.argument("index", type=int)
@click.argument("content")
def memory_edit(index: int, content: str) -> None:
    """Replace one remembered message."""
    if memory_tools.edit_memory(index, content):
        _echo("Updated.")
    else:
        _echo(f"No message at index {index}.")


@memory.command(name="delete")
@click.argument("index", type=int)
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def memory_delete(index: int, yes: bool) -> None:
    """Delete one remembered message (after showing it)."""
    item = memory_tools.get_memory(index)
    if item is None:
        _echo(f"No message at index {index}.")
        return
    _echo(f"  [{item['index']}] {item['role']}: {item['preview']}")
    if not yes and not click.confirm("Delete this message?", default=False):
        _echo("Cancelled.")
        return
    memory_tools.delete_memory(index)
    _echo("Deleted.")


@memory.command(name="forget")
@click.argument("keyword")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def memory_forget(keyword: str, yes: bool) -> None:
    """Delete everything Maya remembers about a keyword."""
    matches = [
        item for item in memory_tools.search_memory(keyword) if item["role"] != "system"
    ]
    if not matches:
        _echo(f"Nothing remembered about: {keyword}")
        return
    for item in matches[:10]:
        _echo(f"  [{item['index']}] {item['role']}: {item['preview']}")
    if len(matches) > 10:
        _echo(f"  ... and {len(matches) - 10} more")
    if not yes and not click.confirm(f"Forget {len(matches)} messages?", default=False):
        _echo("Cancelled.")
        return
    _echo(f"Forgotten: {memory_tools.forget(keyword)} messages.")


@memory.command(name="clear")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def memory_clear(yes: bool) -> None:
    """Delete all remembered chat messages (keeps the persona)."""
    if not yes and not click.confirm("Clear all memory (keeps persona)?", default=False):
        _echo("Cancelled.")
        return
    _echo(f"Cleared: {memory_tools.clear_memory()} messages.")


@memory.command(name="export")
@click.argument("out_path")
@click.password_option()
def memory_export(out_path: str, password: str) -> None:
    """Encrypted export of Maya's memory to a file."""
    result = memory_tools.export_memory(out_path, password)
    _echo(f"Exported {result['messages']} messages -> {result['path']}")


@memory.command(name="import")
@click.argument("in_path")
@click.password_option()
@click.option("--replace", is_flag=True, help="Replace memory instead of appending.")
def memory_import(in_path: str, password: str, replace: bool) -> None:
    """Import an encrypted memory export."""
    try:
        result = memory_tools.import_memory(in_path, password, replace=replace)
    except Exception as exc:  # noqa: BLE001 - wrong password is a normal error
        _echo(f"Import failed: {exc}")
        return
    _echo(f"Imported {result['messages']} messages.")


@main.group(cls=LockedGroup, locked_allow=("unlock", "status"))
def security() -> None:
    """Security: PIN lock/unlock, status, backup code."""


@security.command(name="set-pin")
@click.argument("pin")
@click.option("--old-pin", default=None, help="Current PIN, needed to change it.")
def security_set_pin(pin: str, old_pin: str | None = None) -> None:
    """Set the Maya PIN lock.

    Usage: maya security set-pin 1234
    Change: maya security set-pin 5678 --old-pin 1234
    """
    result = security_manager.set_pin(pin, old_pin)
    _echo(result)
    audit_trail.record("security.set_pin", detail=result)


@security.command(name="unlock")
@click.argument("pin", required=False)
@click.option("--face", "use_face", is_flag=True, help="Unlock with Windows Hello face.")
@click.option("--voice", "use_voice", is_flag=True, help="Unlock with your spoken phrase + voiceprint.")
@click.option("--wav", "wav_file", default=None, help="Voice: verify a WAV file instead of the mic.")
@click.option("--seconds", default=5, show_default=True, help="Voice: microphone seconds.")
@click.option("--timeout", default=60, show_default=True, help="Face: prompt timeout.")
def security_unlock(
    pin: str | None,
    use_face: bool,
    use_voice: bool,
    wav_file: str | None,
    seconds: int,
    timeout: int,
) -> None:
    """Unlock Maya with PIN, Windows Hello face or voice.

    Usage:
      maya security unlock 1234
      maya security unlock --face
      maya security unlock --voice
    """
    security_manager.reload()
    if not security_manager.is_locked():
        _echo("No PIN set. Use 'maya security set-pin <pin>' first.")
        raise SystemExit(1)
    if use_face and use_voice:
        raise click.ClickException("Choose one method: --face or --voice.")
    if pin is not None and (use_face or use_voice):
        raise click.ClickException("Give a PIN or a biometric option, not both.")
    if wav_file and not use_voice:
        raise click.ClickException("--wav is only valid with --voice.")

    if not security_manager.is_session_locked():
        _echo("Maya is already unlocked.")
        return

    if use_face:
        _echo("Windows Hello prompt is open - look at the camera.")
        result = biometrics.face_verify(timeout)
        if not result["ok"]:
            security_manager.record_unauthorized("Face unlock failed")
            raise click.ClickException(f"Face not verified: {result['error']}")
        security_manager.reload()
        _echo(security_manager.unlock("face"))
        return

    if use_voice:
        if wav_file and not Path(wav_file).is_file():
            raise click.ClickException(f"File not found: {wav_file}")
        result = _voice_attempt(wav_file=wav_file, seconds=seconds)
        if not result["ok"]:
            security_manager.record_unauthorized("Voice unlock failed")
            raise click.ClickException(f"Voice not verified: {result['error']}")
        security_manager.reload()
        _echo(security_manager.unlock("voice"))
        return

    if pin is None:
        raise click.ClickException("Give a PIN, or use --face / --voice.")

    _echo(security_manager.verify_pin(pin))


@security.command(name="status")
def security_status() -> None:
    """Show security status (no secrets exposed)."""
    security_manager.reload()
    st = security_manager.status()
    _echo("Security Status:")
    _echo(f"  PIN set: {st['pin_set']}")
    _echo(f"  Session locked: {st['session_locked']}")
    last = st.get("last_unlock")
    if last:
        when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(last["time"]))
        _echo(f"  Last unlock: {last['method']} at {when}")
    else:
        _echo("  Last unlock: never")
    _echo(f"  Failed attempts: {st['failed_attempts']}")
    _echo(f"  Locked out: {st['locked_out']}")
    _echo(f"  Backup code set: {st['backup_code_set']}")
    _echo(f"  Unauthorized alerts: {st['unauthorized_alerts']}")


@security.command(name="alerts")
def security_alerts() -> None:
    """Show unauthorized access alerts."""
    alerts = security_manager.get_unauthorized_alerts()
    if not alerts:
        _echo("No unauthorized access alerts.")
        return
    _echo(f"Unauthorized Access Alerts ({len(alerts)}):")
    for a in alerts:
        _echo(f"  {a['timestamp']} — {a['detail']}")


@security.command(name="watchdog")
@click.option(
    "--idle-minutes", type=float, default=None,
    help="Lock after N minutes without input (0 disables).",
)
@click.option(
    "--max-session-minutes", type=float, default=None,
    help="Lock N minutes after the last unlock (0 disables).",
)
@click.option(
    "--voice-every", type=float, default=None,
    help="Ask for the voice phrase every N minutes (0 disables).",
)
@click.option(
    "--check-seconds", type=float, default=None,
    help="Seconds between checks (default: settings.yaml).",
)
@click.option("--voice-seconds", type=int, default=None, help="Mic seconds per voice check.")
@click.option("--once", is_flag=True, help="Run one check and exit.")
def security_watchdog(
    idle_minutes: float | None,
    max_session_minutes: float | None,
    voice_every: float | None,
    check_seconds: float | None,
    voice_seconds: int | None,
    once: bool,
) -> None:
    """Lock Maya when the session is idle, expired or re-check fails.

    Everything is local and command-driven: Maya never starts this by itself.
    """
    from .tools.watchdog import SessionWatchdog, watchdog_config

    cfg = watchdog_config(
        {
            "idle_lock_minutes": idle_minutes,
            "max_session_minutes": max_session_minutes,
            "voice_check_minutes": voice_every,
            "check_seconds": check_seconds,
            "voice_seconds": voice_seconds,
        }
    )
    dog = SessionWatchdog(manager=security_manager, cfg=cfg)

    def _show(result: dict) -> None:
        stamp = time.strftime("%H:%M:%S")
        if result["action"] == "locked":
            _echo(f"[{stamp}] {result['message']}")
        elif result["action"] == "skipped":
            _echo(f"[{stamp}] Voice check skipped: {result['error']}")
        elif result["action"] == "voice_ok":
            _echo(f"[{stamp}] Voice re-check passed.")

    if once:
        result = dog.tick()
        if result["action"] == "locked":
            _echo(result["message"])
            _echo("Watchdog stopped. Unlock Maya, then start it again.")
        elif result["action"] == "idle":
            _echo(result["message"])
        elif result["action"] == "skipped":
            _echo(f"Voice check skipped: {result['error']}")
        elif result["action"] == "voice_ok":
            _echo("Voice re-check passed.")
        else:
            _echo("No action needed.")
        return

    _echo(f"Watchdog: {dog.summary()}")
    if not dog.idle_available():
        _echo("  Warning: idle detection is unavailable here; idle lock is inactive.")
    _echo("Press Ctrl+C to stop. Maya never starts this by itself.")
    try:
        while True:
            result = dog.tick()
            if result["action"] == "locked":
                _show(result)
                _echo("Watchdog stopped. Unlock Maya, then start it again.")
                break
            if result["action"] == "idle":
                _echo(result["message"])
                _echo("Watchdog stopped.")
                break
            _show(result)
            time.sleep(cfg["check_seconds"])
    except KeyboardInterrupt:
        _echo("\nWatchdog stopped.")


@security.command(name="backup-code")
@click.argument("code")
def security_backup_code(code: str) -> None:
    """Set a backup unlock code (emergency access).

    Usage: maya security backup-code <code>
    """
    _echo(security_manager.set_backup_unlock_code(code))


@main.command()
def lock() -> None:
    """Lock Maya (requires PIN to unlock)."""
    security_manager.reload()
    result = security_manager.lock()
    _echo(result)
    audit_trail.record("security.lock")


def _unlock_session(method: str) -> None:
    """Open the Maya session after a factor has already been verified."""
    security_manager.reload()
    if not security_manager.is_locked():
        _echo("No PIN set - nothing to unlock.")
        return
    result = security_manager.unlock(method)
    _echo(result)
    audit_trail.record("security.unlock", detail=f"method={method}")


def _voice_attempt(
    wav_file: str | None = None,
    text: str | None = None,
    seconds: int = 5,
) -> dict:
    """Run one local voice check (mic, WAV, or phrase-only diagnostic)."""
    if text is not None and not wav_file:
        _echo("[diagnostic] phrase-only check - the voiceprint is not used.")
        return biometrics.voice_verify(text, enforce_speaker=False)
    if wav_file:
        if not Path(wav_file).is_file():
            raise click.ClickException(f"File not found: {wav_file}")
        transcript = biometrics.transcribe_wav(wav_file)
        try:
            vector = biometrics.speaker_vector(wav_file)
        except RuntimeError as exc:
            raise click.ClickException(str(exc))
        return biometrics.voice_verify(transcript, vector)

    _echo(f"Speak now ({seconds}s) ...")
    try:
        wav, peak = voice_stt.record(seconds)
    except Exception as exc:
        raise click.ClickException(f"Microphone error: {exc}")
    try:
        if peak < voice_stt.SILENCE_PEAK:
            raise click.ClickException(f"No mic signal (peak {peak}).")
        transcript = biometrics.transcribe_wav(wav)
        try:
            vector = biometrics.speaker_vector(wav)
        except RuntimeError:
            vector = None
    finally:
        Path(wav).unlink(missing_ok=True)
    return biometrics.voice_verify(transcript, vector)


@main.group(
    name="biometrics",
    cls=LockedGroup,
    locked_allow=("status", "face-check", "face-verify", "face-settings", "voice-verify"),
)
def biometrics_group() -> None:
    """Biometrics: Windows Hello face + local voice verification."""


@biometrics_group.command(name="status")
@click.option("--no-face", is_flag=True, help="Skip the Windows Hello probe.")
def biometrics_status(no_face: bool) -> None:
    """Show face + voice biometric status (no secrets)."""
    st = biometrics.status(face=not no_face)
    face = st["face"]
    _echo("Biometrics Status:")
    if no_face:
        _echo("  face: (skipped)")
    elif face.get("available"):
        _echo("  face: available (Windows Hello)")
    else:
        _echo(f"  face: {face.get('code')} - {face.get('error')}")
    voice = st["voice"]
    _echo(f"  voice enrolled: {voice['enrolled']} ({voice['variants']} phrase variant(s))")
    _echo(f"  voiceprint: {'yes' if voice['speaker'] else 'no'} (threshold {voice['threshold']})")
    _echo(f"  require speaker: {st['require_speaker']}")
    _echo(f"  speaker model: {'found' if st['speaker_model'] else 'missing'}")
    if voice["locked"]:
        _echo(f"  locked: yes ({voice['remaining']}s)")
    _echo(f"  store: {st['store']}")


@biometrics_group.command(name="face-check")
@click.option("--force", is_flag=True, help="Ignore the 30 s cache.")
def biometrics_face_check(force: bool) -> None:
    """Check whether Windows Hello face is available (no prompt)."""
    st = biometrics.face_status(force=force)
    if st["available"]:
        _echo("Windows Hello face: available")
    else:
        _echo(f"Windows Hello face: {st['code']} - {st['error']}")


@biometrics_group.command(name="face-verify")
@click.option("--timeout", default=60, show_default=True, help="Seconds to wait.")
@click.option("--unlock", "do_unlock", is_flag=True, help="Unlock the Maya session on success.")
def biometrics_face_verify(timeout: int, do_unlock: bool) -> None:
    """Show the Windows Hello prompt and verify your face."""
    _echo("Windows Hello prompt is open - look at the camera.")
    st = biometrics.face_verify(timeout)
    if st["ok"]:
        _echo("Face verified.")
        if do_unlock:
            _unlock_session("face")
    else:
        _echo(f"Face not verified: {st['error']}")
        if do_unlock:
            security_manager.reload()
            if security_manager.is_session_locked():
                security_manager.record_unauthorized("Face unlock failed")


@biometrics_group.command(name="face-settings")
def biometrics_face_settings() -> None:
    """Open Windows Sign-in options to enroll/improve face sign-in."""
    st = biometrics.open_face_settings()
    if st["ok"]:
        _echo("Opened Windows Sign-in options.")
    else:
        _echo(f"Could not open Settings: {st['error']}")


@biometrics_group.command(name="voice-enroll")
@click.option("--samples", default=None, type=int, help="Samples to record (default: settings).")
@click.option("--seconds", default=5, show_default=True, help="Seconds per sample.")
@click.option("--wav", "wavs", multiple=True, help="WAV file(s) instead of the mic.")
def biometrics_voice_enroll(samples: int | None, seconds: int, wavs) -> None:
    """Enroll a spoken phrase + voiceprint (stored locally as hash/vector)."""
    samples = samples or biometrics.default_samples()
    transcripts: list[str] = []
    vectors: list[list[float]] = []

    if wavs:
        if len(wavs) < 2:
            raise click.ClickException("Give at least two --wav samples.")
        for path in wavs:
            if not Path(path).is_file():
                raise click.ClickException(f"File not found: {path}")
            _echo(f"Reading {Path(path).name} ...")
            transcripts.append(biometrics.transcribe_wav(path))
            try:
                vectors.append(biometrics.speaker_vector(path))
            except RuntimeError as exc:
                raise click.ClickException(str(exc))
    else:
        _echo(f"Say the SAME short phrase {samples} times (2-14 words).")
        _echo("Example: 'maya open the door'.")
        for index in range(1, samples + 1):
            click.prompt(
                f"Sample {index}/{samples} - press Enter, then speak",
                default="",
                show_default=False,
            )
            try:
                wav, peak = voice_stt.record(seconds)
            except Exception as exc:
                raise click.ClickException(f"Microphone error: {exc}")
            try:
                if peak < voice_stt.SILENCE_PEAK:
                    raise click.ClickException(f"No mic signal (peak {peak}).")
                transcript = biometrics.transcribe_wav(wav)
                vector = biometrics.speaker_vector(wav)
            except RuntimeError as exc:
                raise click.ClickException(str(exc))
            finally:
                Path(wav).unlink(missing_ok=True)
            _echo(f"  heard {len(transcript.split())} word(s)")
            transcripts.append(transcript)
            vectors.append(vector)

    result = biometrics.voice_enroll(transcripts, vectors)
    if not result["ok"]:
        raise click.ClickException(result["error"])
    _echo(
        f"Voice enrolled: {result['variants']} phrase variant(s); "
        f"voiceprint: {'yes' if result['speaker'] else 'no'} "
        f"({result.get('dim', 0)}-dim)"
    )


@biometrics_group.command(name="voice-verify")
@click.option("--wav", "wav_file", default=None, help="Verify a WAV file instead of the mic.")
@click.option("--text", "text", default=None, help="Diagnostic: phrase only, no audio.")
@click.option("--seconds", default=5, show_default=True, help="Mic seconds.")
@click.option("--explain", is_flag=True, help="Show which factor failed.")
@click.option("--unlock", "do_unlock", is_flag=True, help="Unlock the Maya session on success.")
def biometrics_voice_verify(wav_file, text, seconds: int, explain: bool, do_unlock: bool) -> None:
    """Verify your spoken phrase and voiceprint."""
    if do_unlock and text is not None and not wav_file:
        raise click.ClickException(
            "--text is a diagnostic phrase check and cannot unlock Maya."
        )

    result = _voice_attempt(wav_file=wav_file, text=text, seconds=seconds)

    if result["ok"]:
        _echo("Voice verified.")
        if result.get("speaker_score") is not None:
            _echo(f"  speaker similarity: {result['speaker_score']:.3f}")
        if do_unlock:
            _unlock_session("voice")
        return

    _echo(f"Voice not verified: {result['error']}")
    if explain:
        _echo(f"  phrase match: {result.get('passphrase_ok')}")
        score = result.get("speaker_score")
        _echo(f"  speaker similarity: {'n/a' if score is None else f'{score:.3f}'}")
    if do_unlock:
        security_manager.reload()
        if security_manager.is_session_locked():
            security_manager.record_unauthorized("Voice unlock failed")


@biometrics_group.command(name="voice-reset")
@click.option("--yes", is_flag=True, help="Skip the confirmation.")
def biometrics_voice_reset(yes: bool) -> None:
    """Delete the enrolled voice phrase and voiceprint."""
    if not yes:
        click.confirm("Delete the voice phrase and voiceprint?", abort=True)
    result = biometrics.voice_reset()
    if result["ok"]:
        _echo("Voice biometric data deleted.")
    else:
        _echo(f"Error: {result['error']}")


@main.group()
def knowledge() -> None:
    """Knowledge base: index a folder, search its content (local only)."""


@knowledge.command(name="index")
@click.argument("folder", default=".")
def knowledge_index(folder: str) -> None:
    """Index .pdf / .txt / .md files under FOLDER and save the index."""
    index = index_documents(folder)
    if "error" in index:
        _echo(f"Error: {index['error']}")
        return
    if not save_index(index):
        _echo("Error: could not save the knowledge index.")
        return
    _echo(f"Indexed {index['total']} file(s) from {folder}")
    _echo(f"  pdf: {len(index['pdf'])} | txt: {len(index['txt'])} | md: {len(index['md'])}")


@knowledge.command(name="search")
@click.argument("query")
def knowledge_search_cmd(query: str) -> None:
    """Search the saved index for QUERY (content match)."""
    index = load_index()
    if not index:
        _echo("No index yet. Run: maya knowledge index <folder>")
        return
    results = knowledge_search(query, index)
    if not results:
        _echo(f"No matches for '{query}'.")
        return
    _echo(f"Matches for '{query}' ({len(results)}):")
    for r in results:
        _echo(f"  {r['file']}  [{r['match_type']}]")
        preview = r.get("preview", "").replace("\n", " ")
        _echo(f"    {preview[:120]}")


@knowledge.command(name="status")
def knowledge_status() -> None:
    """Show the saved index summary."""
    index = load_index()
    if not index:
        _echo("No index yet. Run: maya knowledge index <folder>")
        return
    _echo("Knowledge Index:")
    _echo(f"  base: {index.get('base', '(not recorded)')}")
    _echo(f"  total: {index.get('total', 0)} file(s)")
    for kind in ("pdf", "txt", "md", "other"):
        _echo(f"  {kind}: {len(index.get(kind, []))}")


MODE_OPTION = click.option(
    "--mode",
    type=click.Choice(["hybrid", "bm25", "semantic"], case_sensitive=False),
    default="hybrid",
    show_default=True,
    help="Retriever: hybrid = BM25 + semantic, or one alone.",
)


@knowledge.command(name="rag-index")
@click.argument("folder")
@click.option("--reset", is_flag=True, help="Rebuild from scratch.")
@click.option("--no-semantic", is_flag=True, help="Skip embeddings (BM25 only).")
def knowledge_rag_index(folder: str, reset: bool, no_semantic: bool) -> None:
    """Chunk + rank-index a folder for retrieval (offline)."""
    summary = rag.index_files(folder, reset=reset, use_embeddings=not no_semantic)
    if "error" in summary:
        _echo(f"Error: {summary['error']}")
        return
    _echo(f"RAG index built from {summary['base']}")
    _echo(f"  files: {summary['files']} (new/changed: {summary['added']}, reused: {summary['reused']})")
    _echo(f"  chunks: {summary['chunks']}")
    if summary.get("embedder"):
        _echo(f"  vectors: {summary['vectors']}/{summary['chunks']} ({summary['embedder']})")
    elif no_semantic:
        _echo("  vectors: skipped (--no-semantic)")
    else:
        _echo("  vectors: none — semantic model not available, BM25 only")
    _echo(f"  saved: {summary['saved']}")
    audit_trail.record(
        "knowledge.rag_index",
        detail=f"files={summary['files']} chunks={summary['chunks']}",
    )


@knowledge.command(name="rag-search")
@click.argument("query")
@click.option("-k", "top_k", default=5, show_default=True, help="Number of chunks.")
@MODE_OPTION
def knowledge_rag_search(query: str, top_k: int, mode: str) -> None:
    """Search the RAG index and show ranked chunks."""
    hits = rag.search(query, k=top_k, mode=mode)
    if not hits:
        _echo(f"No matches ({mode}). Run: maya knowledge rag-index <folder>")
        return
    _echo(f"Top {len(hits)} chunk(s) for '{query}' [{mode}]:")
    for hit in hits:
        preview = " ".join(hit["text"].split())[:140]
        signals = hit.get("signals") or {}
        detail = ""
        if signals:
            parts = []
            if "bm25" in signals:
                parts.append(f"bm25 {signals['bm25']:.2f}")
            if "semantic" in signals:
                parts.append(f"cos {signals['semantic']:.3f}")
            detail = "  (" + ", ".join(parts) + ")"
        _echo(f"  [{hit['score']:.3f}] {hit['path']} #{hit['position']}{detail}")
        _echo(f"      {preview}")


@knowledge.command(name="rag-ask")
@click.argument("query")
@click.option("-k", "top_k", default=4, show_default=True, help="Chunks given to the model.")
@MODE_OPTION
def knowledge_rag_ask(query: str, top_k: int, mode: str) -> None:
    """Answer a question from your documents using the local model (RAG)."""
    prompt, used = rag.build_prompt(query, k=top_k, mode=mode)
    if not prompt:
        _echo(f"Nothing indexed ({mode}). Run: maya knowledge rag-index <folder>")
        return
    _echo(f"Sources [{mode}]: " + ", ".join(f"{h['path']}#{h['position']}" for h in used))
    flagged = sum(len(h.get("filtered_hits") or []) for h in used)
    if flagged:
        _echo(f"[guard] {flagged} instruction-like line(s) removed from the context.")
    reply = engine_bridge.chat(
        [
            {"role": "system", "content": "You answer strictly from the provided context."},
            {"role": "user", "content": prompt},
        ],
        stream=False,
    )
    _echo("")
    _echo(reply)


@knowledge.command(name="rag-status")
def knowledge_rag_status() -> None:
    """Show the RAG index summary."""
    summary = rag.RagIndex.load().summary()
    _echo("RAG Index:")
    _echo(f"  base: {summary['base'] or '(empty)'}")
    _echo(f"  files: {summary['files']}  chunks: {summary['chunks']}")
    _echo(f"  vectors: {summary['vectors']} (dim {summary['dim']})")
    _echo(f"  retriever: {summary['retriever']}")
    _echo(f"  path: {summary['index_path']}")


@main.group()
def audit() -> None:
    """Audit trail: recent important actions (local, append-only)."""


@audit.command(name="tail")
@click.option("--limit", default=20, show_default=True, type=int, help="How many events.")
def audit_tail(limit: int) -> None:
    """Show the most recent audit events."""
    events = audit_trail.tail(limit)
    if not events:
        _echo("No audit events yet.")
        return
    for event in events:
        line = (
            f"{event.get('ts', '?')}  {event.get('status', '?'):<7} "
            f"{event.get('action', '?')}"
        )
        detail = event.get("detail")
        if detail:
            line += f"  - {detail}"
        _echo(line)


@audit.command(name="status")
def audit_status() -> None:
    """Show where the audit log lives and how many events it has."""
    st = audit_trail.status()
    _echo("Audit Log:")
    _echo(f"  path: {st['path']}")
    _echo(f"  exists: {st['exists']}  events: {st['events']}")
    if st["path_override"]:
        _echo(f"  (path overridden by {audit_trail.ENV_AUDIT_LOG})")


@main.command()
@click.option("--json", "as_json", is_flag=True, help="Machine-readable output.")
@click.option("--no-network", is_flag=True, help="Skip the Lemonade probe.")
def doctor(as_json: bool, no_network: bool) -> None:
    """Check this install: config, engine, models, voice, security, disk."""
    checks = doctor_tool.run_checks(check_network=not no_network)
    counts = doctor_tool.summary(checks)
    jsonlog.event(
        "doctor.run",
        failed=counts["fail"],
        warnings=counts["warn"],
        passed=counts["ok"],
    )
    if as_json:
        _echo(json.dumps(checks, indent=2, ensure_ascii=False))
    else:
        _echo("Maya doctor:")
        for check in checks:
            mark = {"ok": "[ok]", "warn": "[warn]", "fail": "[fail]"}.get(
                check["status"], "[?]"
            )
            _echo(f"  {mark:<6} {check['name']}: {check['detail']}")
        _echo("")
        _echo(f"  {counts['ok']} ok, {counts['warn']} warning(s), {counts['fail']} failure(s)")
    if counts["fail"]:
        raise click.ClickException(f"{counts['fail']} check(s) failed.")


@main.group()
def logs() -> None:
    """Structured JSON logs (local only)."""


@logs.command(name="tail")
@click.option("--limit", default=20, show_default=True, type=int, help="How many events.")
@click.option("--json", "as_json", is_flag=True, help="Print raw JSON lines.")
def logs_tail(limit: int, as_json: bool) -> None:
    """Show the most recent structured events."""
    events = jsonlog.tail(limit)
    if not events:
        _echo("No log events yet.")
        return
    if as_json:
        for event in events:
            _echo(json.dumps(event, ensure_ascii=False))
        return
    for event in events:
        stamp = event.get("ts", "?")
        level = str(event.get("level", "info")).upper()
        name = event.get("event", "?")
        extra = " ".join(
            f"{key}={value}"
            for key, value in event.items()
            if key not in {"ts", "level", "event"}
        )
        _echo(f"{stamp}  {level:<5} {name}" + (f"  {extra}" if extra else ""))


@logs.command(name="path")
def logs_path() -> None:
    """Print the active JSONL log path."""
    _echo(str(jsonlog.log_path()))


@main.result_callback()
def _log_cli_result(result: object, **kwargs: object) -> None:
    """Record completed CLI commands in the structured log."""
    ctx = click.get_current_context(silent=True)
    command = ctx.invoked_subcommand if ctx is not None else None
    jsonlog.event("cli.command", command=command or "maya")


@main.command(name="briefing")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable output.")
def briefing_cmd(as_json: bool) -> None:
    """Today's to-dos, reminders, schedule, system and alerts."""
    data = briefing_tool.build_briefing()
    jsonlog.event(
        "briefing.show",
        todos=len(data["todos"]),
        reminders=len(data["reminders"]),
        alerts=len(data["alerts"]),
    )
    if as_json:
        _echo(json.dumps(data, indent=2, ensure_ascii=False))
        return
    for line in briefing_tool.render_text(data):
        _echo(line)


@main.group()
def expense() -> None:
    """Expenses: add, list and summarise (offline, no bank link)."""


@expense.command(name="add")
@click.argument("amount")
@click.option("--category", "-c", default=expenses.DEFAULT_CATEGORY, show_default=True)
@click.option("--note", "-n", default="", help="Short note")
@click.option("--day", default=None, help="Date YYYY-MM-DD (default: today)")
def expense_add(amount: str, category: str, note: str, day: str | None) -> None:
    """Add one expense."""
    try:
        entry = expenses.add_expense(amount, category=category, note=note, day=day)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo(f"Added {entry['amount']:.2f} ({entry['category']}) on {entry['date']}")


@expense.command(name="list")
@click.option("--month", default=None, help="Filter to YYYY-MM")
@click.option("--limit", default=20, show_default=True, type=int)
def expense_list(month: str | None, limit: int) -> None:
    """List recorded expenses."""
    items = expenses.list_expenses(month=month)
    if not items:
        _echo("No expenses recorded.")
        return
    for item in items[-max(1, limit):]:
        note = f" - {item['note']}" if item.get("note") else ""
        _echo(
            f"{item['date']}  {item['amount']:>10.2f}  {item['category']}{note}"
        )


@expense.command(name="summary")
@click.option("--month", default=None, help="Filter to YYYY-MM")
def expense_summary(month: str | None) -> None:
    """Totals by category."""
    data = expenses.summary(month=month)
    scope = month or "all time"
    _echo(f"Expenses ({scope}): {data['count']} item(s), total {data['total']:.2f}")
    if not data["by_category"]:
        return
    for category, total in data["by_category"].items():
        share = (total / data["total"] * 100) if data["total"] else 0
        _echo(f"  {category:<12} {total:>10.2f}  ({share:.0f}%)")


@main.group()
def habit() -> None:
    """Habit tracker (offline): add, list, done, undo, stats, remove."""


@habit.command(name="add")
@click.argument("name")
def habit_add(name: str) -> None:
    """Add a habit to track."""
    try:
        entry = habits_tool.add_habit(name)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo(f"Habit added: {entry['name']}")


@habit.command(name="list")
def habit_list() -> None:
    """List habits with streaks."""
    items = habits_tool.list_habits()
    if not items:
        _echo("No habits yet. Add one: maya habit add \"Workout\"")
        return
    for item in items:
        box = "[x]" if item["done_today"] else "[ ]"
        _echo(
            f"  {box} {item['name']}  streak {item['streak']}  "
            f"best {item['best_streak']}  done {item['done_count']}"
        )


@habit.command(name="done")
@click.argument("name")
@click.option("--date", "day", default=None, help="Date YYYY-MM-DD (default: today)")
def habit_done(name: str, day: str | None) -> None:
    """Mark a habit done for a day."""
    try:
        result = habits_tool.mark_done(name, day)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    if result["added"]:
        _echo(
            f"Marked '{result['name']}' done on {result['date']} "
            f"(streak {result['streak']})."
        )
    else:
        _echo(
            f"'{result['name']}' was already done on {result['date']} "
            f"(streak {result['streak']})."
        )


@habit.command(name="undo")
@click.argument("name")
@click.option("--date", "day", default=None, help="Date YYYY-MM-DD (default: today)")
def habit_undo(name: str, day: str | None) -> None:
    """Remove a done mark for a day."""
    try:
        result = habits_tool.undo_done(name, day)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    if result["removed"]:
        _echo(f"Undid '{result['name']}' for {result['date']} (streak {result['streak']}).")
    else:
        _echo(f"'{result['name']}' was not marked done on {result['date']}.")


@habit.command(name="stats")
@click.argument("name", required=False, default=None)
def habit_stats(name: str | None) -> None:
    """Show overall stats or stats for one habit."""
    try:
        data = habits_tool.habit_stats(name)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    if name:
        _echo(f"{data['name']}:")
        _echo(f"  done today: {'yes' if data['done_today'] else 'no'}")
        _echo(f"  current streak: {data['streak']} day(s)")
        _echo(f"  best streak: {data['best_streak']} day(s)")
        _echo(f"  last 7 days: {data['last_7_days_done']}/7")
        _echo(f"  total done: {data['done_count']}")
        return
    _echo(f"Habits: {data['habits']}")
    _echo(f"Done today: {data['done_today']}/{data['habits']} ({data['today_percent']}%)")
    _echo(
        f"Last 7 days: {data['last_7_days_done']}/{data['habits'] * 7} "
        f"({data['last_7_days_percent']}%)"
    )
    _echo(f"Best streak: {data['best_streak']} day(s)")
    for row in data["week"]:
        _echo(f"  {row['date']}  {row['done']}/{row['total']}")


@habit.command(name="remove")
@click.argument("name")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def habit_remove(name: str, yes: bool) -> None:
    """Remove a habit and its history."""
    try:
        target = habits_tool.get_habit(name)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    if not yes and not click.confirm(
        f"Remove habit '{target['name']}' and its history?", default=False
    ):
        _echo("Cancelled.")
        return
    try:
        removed = habits_tool.remove_habit(name)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo(f"Habit removed: {removed['name']}")


@main.group()
def birthday() -> None:
    """Birthday reminders (offline): add, list, upcoming, remove."""


@birthday.command(name="add")
@click.argument("name")
@click.argument("date_value")
@click.option("--note", "-n", default="", help="Short note.")
def birthday_add(name: str, date_value: str, note: str) -> None:
    """Add a birthday (YYYY-MM-DD or MM-DD)."""
    try:
        entry = birthdays_tool.add_birthday(name, date_value, note)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo(f"Birthday added: {entry['name']} ({entry['date']})")


@birthday.command(name="list")
def birthday_list() -> None:
    """List saved birthdays."""
    entries = birthdays_tool.list_birthdays()
    if not entries:
        _echo("No birthdays saved.")
        return
    upcoming = {
        item["id"]: item
        for item in birthdays_tool.upcoming_birthdays(days=366)
    }
    for entry in entries:
        when = upcoming.get(entry["id"])
        next_text = ""
        if when:
            next_text = f"  next in {when['days_until']} day(s) ({when['next_date']})"
        note = f"  - {entry['note']}" if entry.get("note") else ""
        _echo(f"  {entry['date']}  {entry['name']}{next_text}{note}")


@birthday.command(name="upcoming")
@click.option("--days", default=birthdays_tool.DEFAULT_UPCOMING_DAYS, show_default=True, type=int)
def birthday_upcoming(days: int) -> None:
    """Show upcoming birthdays within a window of days."""
    try:
        items = birthdays_tool.upcoming_birthdays(days=days)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    if not items:
        _echo(f"No birthdays in the next {days} day(s).")
        return
    for item in items:
        when = "today" if item["days_until"] == 0 else f"in {item['days_until']} day(s)"
        age = f", turns {item['age']}" if item.get("age") is not None else ""
        note = f" - {item['note']}" if item.get("note") else ""
        _echo(f"  {when}: {item['name']} ({item['next_date']}{age}){note}")


@birthday.command(name="remove")
@click.argument("name_or_id")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def birthday_remove(name_or_id: str, yes: bool) -> None:
    """Remove a birthday."""
    try:
        target = birthdays_tool.find_birthday(name_or_id)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    if not yes and not click.confirm(
        f"Remove birthday for '{target['name']}' ({target['date']})?", default=False
    ):
        _echo("Cancelled.")
        return
    try:
        removed = birthdays_tool.remove_birthday(target["id"])
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo(f"Birthday removed: {removed['name']} ({removed['date']})")


@main.group()
def clipboard() -> None:
    """Clipboard: read/write and saved snapshots (local, permission-gated)."""


@main.group()
def shortcuts() -> None:
    """Keyboard shortcut reference (offline): list, search, categories, show."""


def _shortcut_line(item: dict) -> str:
    return f"  {item['keys']:<28} {item['description']}"


@shortcuts.command(name="list")
@click.option("--category", "-c", default=None, help="Limit to one category.")
def shortcuts_list(category: str | None) -> None:
    """List shortcuts, optionally filtered by category."""
    try:
        items = shortcuts_tool.list_shortcuts(category)
    except ValueError as exc:
        raise click.ClickException(str(exc))
    if category:
        cat_id = items[0]["category"] if items else category
        _echo(f"{shortcuts_tool.CATEGORY_DISPLAY.get(cat_id, cat_id)}:")
        for item in items:
            _echo(_shortcut_line(item))
        return
    for cat in shortcuts_tool.list_categories():
        _echo(f"{cat['name']}:")
        for item in shortcuts_tool.list_shortcuts(cat["id"]):
            _echo(_shortcut_line(item))


@shortcuts.command(name="search")
@click.argument("query", nargs=-1, required=True)
def shortcuts_search(query: tuple) -> None:
    """Search shortcut keys and descriptions."""
    text = " ".join(query)
    items = shortcuts_tool.search_shortcuts(text)
    if not items:
        _echo(f"No shortcuts found for '{text}'.")
        return
    _echo(f"Shortcuts matching '{text}' ({len(items)}):")
    for item in items:
        _echo(_shortcut_line(item))


@shortcuts.command(name="categories")
def shortcuts_categories() -> None:
    """List shortcut categories and counts."""
    for cat in shortcuts_tool.list_categories():
        _echo(f"  {cat['name']}: {cat['count']} shortcut(s)  (id: {cat['id']})")


@shortcuts.command(name="show")
@click.argument("shortcut_id")
def shortcuts_show(shortcut_id: str) -> None:
    """Show one shortcut by id."""
    item = shortcuts_tool.get_shortcut(shortcut_id)
    if item is None:
        raise click.ClickException(f"shortcut not found: {shortcut_id}")
    _echo(f"{item['keys']}")
    _echo(f"{item['description']}")
    _echo(f"Category: {shortcuts_tool.CATEGORY_DISPLAY.get(item['category'], item['category'])}")
    _echo(f"Id: {item['id']}")


@clipboard.command(name="read")
@click.option("--save", is_flag=True, help="Also save the text to clipboard history.")
def clipboard_read(save: bool) -> None:
    """Read the current clipboard (asks permission)."""
    try:
        text = clipboard_tool.capture_clipboard()
    except RuntimeError as exc:
        raise click.ClickException(str(exc))
    if text is None:
        _echo("Cancelled.")
        return
    if not text.strip():
        _echo("Clipboard is empty.")
        return
    _echo(text)
    if save:
        try:
            result = clipboard_tool.save_clipboard_item(text)
        except (ValueError, OSError) as exc:
            raise click.ClickException(str(exc))
        if result is None:
            _echo("Clipboard is empty.")
        elif result["duplicate"]:
            _echo("Already saved as the most recent item.")
        else:
            _echo("Saved to clipboard history.")


@clipboard.command(name="save")
def clipboard_save() -> None:
    """Save the current clipboard as a history snapshot (asks permission)."""
    try:
        result = clipboard_tool.save_clipboard_item()
    except PermissionError:
        _echo("Cancelled.")
        return
    except (ValueError, RuntimeError, OSError) as exc:
        raise click.ClickException(str(exc))
    if result is None:
        _echo("Clipboard is empty. Nothing saved.")
        return
    if result["duplicate"]:
        _echo("Already saved as the most recent item.")
        return
    size = len(result["text"].encode("utf-8"))
    _echo(f"Saved clipboard item ({size} bytes).")


@clipboard.command(name="list")
@click.option("--limit", default=20, show_default=True, type=int, help="How many items to show.")
def clipboard_list(limit: int) -> None:
    """List saved clipboard snapshots (short previews only)."""
    items = clipboard_tool.list_clipboard_history(limit)
    if not items:
        _echo("Clipboard history is empty.")
        return
    for index, item in enumerate(items, start=1):
        preview = clipboard_tool.preview_text(item["text"])
        _echo(f"  [{index}] {item['saved_at']}  {preview}")


@clipboard.command(name="show")
@click.argument("index_or_id")
def clipboard_show(index_or_id: str) -> None:
    """Show one saved snapshot in full."""
    try:
        item = clipboard_tool.get_clipboard_item(index_or_id)
    except ValueError as exc:
        raise click.ClickException(str(exc))
    _echo(item["text"])


@clipboard.command(name="copy")
@click.argument("index_or_id")
def clipboard_copy(index_or_id: str) -> None:
    """Copy a saved snapshot back to the real clipboard (asks permission)."""
    try:
        copied = clipboard_tool.copy_clipboard_item(index_or_id)
    except ValueError as exc:
        raise click.ClickException(str(exc))
    except RuntimeError as exc:
        raise click.ClickException(str(exc))
    if not copied:
        _echo("Cancelled.")
        return
    _echo("Copied saved clipboard item to clipboard.")


@clipboard.command(name="delete")
@click.argument("index_or_id")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def clipboard_delete(index_or_id: str, yes: bool) -> None:
    """Delete one saved snapshot."""
    try:
        item = clipboard_tool.get_clipboard_item(index_or_id)
    except ValueError as exc:
        raise click.ClickException(str(exc))
    items = clipboard_tool.list_clipboard_history(clipboard_tool.MAX_ITEMS)
    position = next(
        (index for index, row in enumerate(items, start=1) if row["id"] == item["id"]),
        1,
    )
    if not yes and not click.confirm(
        f"Delete saved clipboard item #{position}?", default=False
    ):
        _echo("Cancelled.")
        return
    try:
        clipboard_tool.delete_clipboard_item(item["id"])
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo(f"Deleted saved clipboard item #{position}.")


@clipboard.command(name="clear")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def clipboard_clear(yes: bool) -> None:
    """Remove all saved clipboard snapshots."""
    items = clipboard_tool.list_clipboard_history(clipboard_tool.MAX_ITEMS)
    if not items:
        _echo("Clipboard history is empty.")
        return
    if not yes and not click.confirm(
        f"Clear all {len(items)} saved clipboard item(s)?", default=False
    ):
        _echo("Cancelled.")
        return
    try:
        count = clipboard_tool.clear_clipboard_history()
    except OSError as exc:
        raise click.ClickException(str(exc))
    _echo(f"Cleared {count} saved clipboard item(s).")


def _fmt_num(value: object) -> str:
    if isinstance(value, bool) or value is None:
        return "N/A"
    try:
        return f"{float(value):g}"
    except (TypeError, ValueError):
        return str(value)


@main.group()
def vault() -> None:
    """Local encrypted password vault (master password prompted hidden)."""


def _vault_master(prompt: str = "Master password") -> str:
    return click.prompt(prompt, hide_input=True, default="", show_default=False)


@vault.command(name="init")
def vault_init() -> None:
    """Create a new encrypted local vault."""
    if vault_tool.vault_exists():
        raise click.ClickException("Vault already exists.")
    password = click.prompt(
        "Master password",
        hide_input=True,
        confirmation_prompt=True,
        default="",
        show_default=False,
    )
    try:
        vault_tool.init_vault(password)
    except (vault_tool.VaultError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo("Vault created.")


@vault.command(name="add")
@click.argument("name")
@click.option("--username", default="", help="Username or email for this entry.")
@click.option("--generate", is_flag=True, help="Generate a strong random password.")
def vault_add(name: str, username: str, generate: bool) -> None:
    """Add a vault entry (asks for master password, then entry password)."""
    master = _vault_master()
    try:
        data = vault_tool.unlock_vault(master)
        if vault_tool.get_entry(data, name) is not None:
            raise click.ClickException(f"entry already exists: {name}")
        if generate:
            entry_password = vault_tool.generate_password()
        else:
            entry_password = click.prompt(
                f"Password for {name}",
                hide_input=True,
                confirmation_prompt=True,
                default="",
                show_default=False,
            )
        entry = vault_tool.add_entry(
            data, name, entry_password, username=username
        )
        vault_tool.save_vault(data, master)
    except click.ClickException:
        raise
    except (vault_tool.VaultError, ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    line = f"Saved vault entry: {entry['name']}"
    if entry["username"]:
        line += f" (username: {entry['username']})"
    _echo(line)
    if generate:
        _echo(
            f"Generated a {len(entry_password)}-character password for {entry['name']}. "
            f"View it with 'maya vault get {entry['name']} --show'."
        )


@vault.command(name="list")
def vault_list() -> None:
    """List saved vault entry names and usernames (never passwords)."""
    master = _vault_master()
    try:
        entries = vault_tool.list_entries(vault_tool.unlock_vault(master))
    except (vault_tool.VaultError, OSError) as exc:
        raise click.ClickException(str(exc))
    if not entries:
        _echo("Vault is empty.")
        return
    _echo(f"Vault entries ({len(entries)}):")
    for entry in entries:
        username = entry.get("username") or "-"
        line = f"  {entry['name']}  username: {username}"
        if entry.get("updated_at"):
            line += f"  updated: {entry['updated_at']}"
        _echo(line)


def _vault_verify_hello(data: dict) -> None:
    """Require Windows Hello when the vault opted in to the reveal gate."""
    if not vault_tool.hello_required(data):
        return
    result = biometrics.face_verify()
    if not result.get("ok"):
        detail = result.get("error") or "verification failed"
        raise click.ClickException(f"Windows Hello verification failed: {detail}")


@vault.group(name="hello")
def vault_hello() -> None:
    """Optional Windows Hello gate before revealing or copying passwords."""


@vault_hello.command(name="status")
def vault_hello_status() -> None:
    """Show whether Windows Hello is required for password reveal."""
    master = _vault_master()
    try:
        enabled = vault_tool.hello_required(vault_tool.unlock_vault(master))
    except (vault_tool.VaultError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo(
        "Windows Hello required: yes"
        if enabled
        else "Windows Hello required: no"
    )


@vault_hello.command(name="enable")
def vault_hello_enable() -> None:
    """Require a successful Windows Hello check before revealing passwords."""
    master = _vault_master()
    try:
        data = vault_tool.unlock_vault(master)
    except (vault_tool.VaultError, OSError) as exc:
        raise click.ClickException(str(exc))
    status = biometrics.face_status()
    if not status.get("available"):
        detail = status.get("error") or "Windows Hello is not available."
        raise click.ClickException(
            f"{detail} Set it up in Windows Settings > Accounts > Sign-in options."
        )
    result = biometrics.face_verify()
    if not result.get("ok"):
        detail = result.get("error") or "verification failed"
        raise click.ClickException(
            f"Windows Hello verification failed: {detail}"
        )
    try:
        vault_tool.set_hello_required(data, True)
        vault_tool.save_vault(data, master)
    except (vault_tool.VaultError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo("Windows Hello required for vault password reveal.")


@vault_hello.command(name="disable")
def vault_hello_disable() -> None:
    """Stop requiring Windows Hello (master password is still required)."""
    master = _vault_master()
    try:
        data = vault_tool.unlock_vault(master)
        vault_tool.set_hello_required(data, False)
        vault_tool.save_vault(data, master)
    except (vault_tool.VaultError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo("Windows Hello no longer required for vault password reveal.")


@vault.command(name="get")
@click.argument("name")
@click.option("--show", is_flag=True, help="Show the entry password explicitly.")
@click.option("--copy", is_flag=True, help="Copy the password to the clipboard (default).")
@click.option(
    "--clear-after",
    "clear_after",
    type=click.IntRange(min=0, max=clipboard_autoclear_tool.MAX_CLEAR_SECONDS),
    default=clipboard_autoclear_tool.DEFAULT_CLEAR_SECONDS,
    show_default=True,
    help="Seconds before clearing the copied password from the clipboard (0 disables).",
)
@click.option("--no-clear", is_flag=True, help="Keep the copied password on the clipboard.")
def vault_get(
    name: str, show: bool, copy: bool, clear_after: int, no_clear: bool
) -> None:
    """Copy an entry password to the clipboard, or --show it explicitly."""
    if show and copy:
        raise click.ClickException("Choose either --show or --copy.")
    master = _vault_master()
    try:
        data = vault_tool.unlock_vault(master)
        entry = vault_tool.get_entry(data, name)
    except (vault_tool.VaultError, OSError) as exc:
        raise click.ClickException(str(exc))
    if entry is None:
        raise click.ClickException(f"entry not found: {name}")
    _vault_verify_hello(data)
    if show:
        _echo(f"Name: {entry['name']}")
        if entry.get("username"):
            _echo(f"Username: {entry['username']}")
        _echo(f"Password: {entry['password']}")
        return
    result = clipboard_tool.write_clipboard(entry["password"])
    if result == "Cancelled":
        _echo("Cancelled.")
        return
    if result != "Clipboard updated":
        raise click.ClickException(str(result))
    _echo(f"Copied password for {entry['name']} to clipboard.")
    if no_clear or clear_after <= 0:
        return
    if clipboard_autoclear_tool.schedule_clear(entry["password"], clear_after):
        _echo(f"Clipboard will be cleared in {clear_after} seconds.")
    else:
        _echo("Could not schedule clipboard auto-clear; clear it manually.")


@vault.command(name="remove")
@click.argument("name")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def vault_remove(name: str, yes: bool) -> None:
    """Remove one vault entry."""
    master = _vault_master()
    try:
        data = vault_tool.unlock_vault(master)
        entry = vault_tool.get_entry(data, name)
    except (vault_tool.VaultError, OSError) as exc:
        raise click.ClickException(str(exc))
    if entry is None:
        raise click.ClickException(f"entry not found: {name}")
    if not yes and not click.confirm(f"Remove vault entry {entry['name']}?", default=False):
        _echo("Cancelled.")
        return
    try:
        vault_tool.remove_entry(data, entry["name"])
        vault_tool.save_vault(data, master)
    except (vault_tool.VaultError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo(f"Removed vault entry: {entry['name']}")


@vault.command(name="change-password")
def vault_change_password() -> None:
    """Change the vault master password."""
    old_password = click.prompt(
        "Current master password", hide_input=True, default="", show_default=False
    )
    new_password = click.prompt(
        "New master password",
        hide_input=True,
        confirmation_prompt=True,
        default="",
        show_default=False,
    )
    try:
        vault_tool.change_master_password(old_password, new_password)
    except (vault_tool.VaultError, ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo("Master password changed.")


@main.group()
def emergency() -> None:
    """Emergency mode: local contacts and permission-gated alert (no SMS/calls)."""


@emergency.group(name="contact")
def emergency_contact() -> None:
    """Manage local emergency contacts."""


@emergency_contact.command(name="add")
@click.argument("name")
@click.argument("phone")
@click.option("--note", default="", help="Optional note (relation, address, etc.).")
def emergency_contact_add(name: str, phone: str, note: str) -> None:
    """Add an emergency contact."""
    try:
        contact = emergency_tool.add_contact(name, phone, note)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo(f"Saved emergency contact: {contact['name']} ({contact['phone']})")


@emergency_contact.command(name="list")
def emergency_contact_list() -> None:
    """List saved emergency contacts."""
    contacts = emergency_tool.list_contacts()
    if not contacts:
        _echo("No emergency contacts saved.")
        return
    for contact in contacts:
        line = f"  {contact['name']}: {contact['phone']}"
        if contact.get("note"):
            line += f"  ({contact['note']})"
        _echo(line)


@emergency_contact.command(name="remove")
@click.argument("name")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def emergency_contact_remove(name: str, yes: bool) -> None:
    """Remove an emergency contact."""
    try:
        contact = emergency_tool.list_contacts()
        matches = [
            item for item in contact
            if item["name"].casefold() == name.strip().casefold() or item["id"] == name.strip()
        ]
    except OSError as exc:
        raise click.ClickException(str(exc))
    if not matches:
        raise click.ClickException(f"contact not found: {name}")
    if not yes and not click.confirm(
        f"Remove emergency contact {matches[0]['name']}?", default=False
    ):
        _echo("Cancelled.")
        return
    try:
        removed = emergency_tool.remove_contact(name)
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc))
    _echo(f"Removed emergency contact: {removed['name']}")


@emergency.command(name="alert")
@click.option("--message", default="", help="Message shown on the emergency card.")
@click.option("--no-sound", is_flag=True, help="Do not play the short alarm sound.")
@click.option("--no-notify", is_flag=True, help="Do not show a Windows notification.")
def emergency_alert(message: str, no_sound: bool, no_notify: bool) -> None:
    """Show the emergency card (asks permission; never sends SMS/calls)."""
    result = emergency_tool.trigger_alert(
        message=message,
        sound=not no_sound,
        notify=not no_notify,
    )
    if result.get("cancelled"):
        _echo("Cancelled.")
        return
    _echo(result["card_text"])
    sound = result.get("sound")
    if sound is not None:
        if sound.get("ok"):
            _echo("Sound played.")
        else:
            _echo(f"Sound unavailable: {sound.get('error') or 'unknown error'}")
    notify = result.get("notify")
    if notify is not None:
        if notify.get("ok"):
            _echo("Windows notification shown.")
        else:
            _echo(f"Windows notification unavailable: {notify.get('error') or 'unknown error'}")


@main.group()
def notifications() -> None:
    """Windows notifications: access status and local summary (read-only)."""


def _print_settings_steps(steps: list) -> None:
    if not steps:
        return
    _echo("To enable access:")
    for step in steps:
        _echo(f"  - {step}")


@notifications.command(name="status")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable output.")
def notifications_status(as_json: bool) -> None:
    """Show Windows notification-listener access status."""
    result = notifications_tool.notification_status()
    if as_json:
        _echo(json.dumps(result, indent=2, ensure_ascii=False))
        return
    _echo(f"Notification access: {result.get('access', 'Unavailable')}")
    if not result.get("ok"):
        _echo(f"Status: {result.get('error') or 'unavailable'}")
        _print_settings_steps(result.get("settings_steps") or [])


@notifications.command(name="summary")
@click.option("--limit", default=notifications_tool.DEFAULT_LIMIT, show_default=True, type=int, help="How many recent notifications to read.")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable output.")
def notifications_summary(limit: int, as_json: bool) -> None:
    """Summarize recent Windows notifications grouped by app (local only)."""
    try:
        result = notifications_tool.summary(limit=limit)
    except ValueError as exc:
        raise click.ClickException(str(exc))
    if as_json:
        _echo(json.dumps(result, indent=2, ensure_ascii=False))
        return
    if not result.get("ok"):
        _echo(f"Could not read notifications: {result.get('error') or 'unavailable'}")
        _print_settings_steps(result.get("settings_steps") or [])
        return
    if not result.get("groups"):
        _echo("No recent notifications.")
        return
    _echo(
        f"Recent notifications ({result.get('shown', 0)} read, "
        f"{result.get('group_count', len(result['groups']))} app(s)):"
    )
    for group in result["groups"]:
        line = f"  {group['app']} ({group['count']})"
        if group.get("latest_title"):
            line += f": {group['latest_title']}"
        if group.get("latest_time"):
            line += f"  [{group['latest_time']}]"
        _echo(line)
        body = notifications_tool.preview_text(group.get("latest_body") or "")
        if body:
            _echo(f"    {body}")


@main.command(name="weather")
@click.option("--city", default=None, help="City name (default: weather.city in settings.yaml).")
@click.option("--days", default=weather_tool.DEFAULT_DAYS, show_default=True, type=int, help="Forecast days (1-3).")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable output.")
def weather_now(city: str | None, days: int, as_json: bool) -> None:
    """Fetch current weather and a short forecast via Open-Meteo (asks permission first)."""
    try:
        data = weather_tool.get_weather(city=city, days=days)
    except PermissionError:
        _echo("Cancelled.")
        return
    except (ValueError, RuntimeError) as exc:
        raise click.ClickException(str(exc))
    if as_json:
        _echo(json.dumps(data, indent=2, ensure_ascii=False))
        return
    where = ", ".join(
        part for part in (data.get("city"), data.get("admin1"), data.get("country")) if part
    )
    _echo(f"Weather for {where} ({data.get('provider')}):")
    current = data.get("current") or {}
    if current.get("temperature") is not None:
        line = f"Now: {_fmt_num(current.get('temperature'))} C"
        if current.get("feels_like") is not None:
            line += f" (feels like {_fmt_num(current.get('feels_like'))} C)"
        if current.get("condition"):
            line += f", {current['condition']}"
        _echo(line)
    details = []
    if current.get("humidity") is not None:
        details.append(f"Humidity: {_fmt_num(current.get('humidity'))}%")
    if current.get("wind_kmh") is not None:
        details.append(f"Wind: {_fmt_num(current.get('wind_kmh'))} km/h")
    if details:
        _echo("  ".join(details))
    for index, day in enumerate(data.get("daily") or []):
        high = _fmt_num(day.get("high"))
        low = _fmt_num(day.get("low"))
        condition = day.get("condition") or ""
        if index == 0:
            _echo(f"Today: high {high} C / low {low} C, {condition}")
        else:
            _echo(f"{day.get('date')}: high {high} C / low {low} C, {condition}")


@main.group()
def voice() -> None:
    """Voice: TTS, STT, wake word."""


@voice.command(name="speak")
@click.argument("text")
@click.option("--lang", default="english", help="Language: english or tamil")
@click.option(
    "--engine",
    default=None,
    type=click.Choice(["auto", "kuyil", "piper", "sapi"]),
    help="TTS engine (default: voice.tts.engine in settings.yaml)",
)
def voice_speak(text: str, lang: str, engine: str | None) -> None:
    """Speak text using local TTS.

    Usage: maya voice speak "Hello" --lang english
           maya voice speak "Vanakkam da" --lang tamil --engine kuyil
    """
    _echo(speak(text, lang, engine))


@voice.command(name="listen")
@click.argument("audio_path")
@click.option("--lang", default="en", show_default=True, help="en | en-in")
def voice_listen(audio_path: str, lang: str) -> None:
    """Transcribe an audio file using local STT.

    Usage: maya voice listen recording.wav
    """
    _echo(listen(audio_path, lang))


@voice.command(name="mic")
@click.option("--seconds", default=6, show_default=True, help="Recording length (1-15).")
@click.option("--lang", default="en", show_default=True, help="en | en-in")
def voice_mic(seconds: int, lang: str) -> None:
    """Record from the microphone and print the transcript (offline Vosk)."""
    _echo(f"Listening for {seconds}s... (speak now)")
    _echo(listen_mic(seconds, lang))


@voice.group(name="clap")
def voice_clap_group() -> None:
    """3-clap wake detection (offline, does not launch anything by default)."""


@voice_clap_group.command(name="status")
def voice_clap_status() -> None:
    """Show clap-listener settings and verify the detection logic."""
    st = voice_clap.status()
    _echo("Clap Wake Status:")
    _echo(f"  microphone: {'available' if st['windows_mic'] else 'not available'}")
    _echo(f"  threshold: {st['threshold']}  count: {st['count']}")
    _echo(f"  gap: {st['min_gap']}s-{st['max_gap']}s  window: {st['window']}s")
    _echo(f"  cooldown: {st['cooldown']}s")
    _echo(f"  logic self-test: {'ok' if st['logic_ok'] else 'FAILED'}")


@voice_clap_group.command(name="test")
def voice_clap_test() -> None:
    """Verify the detector with synthetic claps (no microphone needed)."""
    ok = voice_clap.simulate()
    _echo("Clap logic: ok" if ok else "Clap logic: FAILED")


@voice_clap_group.command(name="listen")
@click.option("--once", is_flag=True, help="Exit after the first detection.")
@click.option("--seconds", default=30, show_default=True, help="Safety time limit.")
def voice_clap_listen(once: bool, seconds: int) -> None:
    """Listen for the clap pattern (prints when detected, launches nothing)."""
    _echo(f"Listening for claps ({seconds}s limit)...")
    result = voice_clap.listen(once=once, verbose=True, max_seconds=seconds)
    _echo(f"Done. triggers={result['triggers']} device={result['device']}")
    if result["reason"]:
        _echo(f"  stopped: {result['reason']}")


@voice.command(name="wake")
def voice_wake() -> None:
    """Print Maya's wake response."""
    _echo(wake_reply())


@voice.command(name="check-wake")
@click.argument("text")
def voice_check_wake(text: str) -> None:
    """Check if text contains a wake phrase.

    Usage: maya voice check-wake "Maya, Maya, Maya"
    """
    if check_wake(text):
        _echo("Wake phrase detected!")
    else:
        _echo("No wake phrase.")


@voice.command(name="status")
def voice_status_cmd() -> None:
    """Show voice subsystem status."""
    st = voice_status()
    _echo("Voice Status:")
    _echo(f"  Piper available: {st['piper_available']}")
    _echo(f"  TTS English ready: {st['tts_english_ready']}")
    _echo(f"  TTS Tamil ready: {st['tts_tamil_ready']}")
    _echo(f"  Whisper available: {st['whisper_available']}")
    _echo(f"  Vosk installed: {st['vosk_installed']}")
    models = ", ".join(f"{k}={'yes' if v else 'no'}" for k, v in st["stt_models"].items())
    _echo(f"  STT models: {models}")
    _echo(f"  STT ready: {st['stt_ready']}")
    if st.get("input_devices"):
        _echo(f"  Mic: {st['input_devices'][0]}")
    _echo(f"  Voice dir: {st['voice_dir']}")


# ── Engine (CPU / GPU / NPU) ───────────────────────────────────────


@main.group()
def engine() -> None:
    """Local engine: CPU/GPU/NPU status, switching, benchmark."""


def _engine_manager(hardware: str | None = None):
    """Load the Engine package through the locator; fail with a clear message."""
    from .config import load_settings
    from .engine.backend_manager import get_manager

    settings = load_settings()
    if hardware:
        engine_cfg = dict(settings.get("engine") or {})
        engine_cfg["hardware"] = hardware
        settings = {**settings, "engine": engine_cfg}
    manager = get_manager(settings, force=bool(hardware))
    if manager is None:
        raise click.ClickException(
            "Engine package not found. Expected MAYA AI/Engine next to JARVIS."
        )
    return manager


@engine.command(name="status")
@click.option(
    "--hardware",
    type=click.Choice(["auto", "cpu", "gpu", "npu"]),
    default=None,
    help="Check a specific backend without changing settings.",
)
def engine_status_cmd(hardware: str | None) -> None:
    """Show the selected backend, hardware, and readiness."""
    manager = _engine_manager(hardware)
    status = manager.status(use_cache=False)
    _echo("Engine Status:")
    _echo(f"  Requested: {status.requested}")
    _echo(f"  Selected: {status.selected or '-'} ({status.device or '-'})")
    _echo(f"  Model: {status.model or '-'}")
    _echo(f"  Ready: {status.ready}")
    _echo(f"  Server up: {status.server_up}")
    hw = status.hardware
    if hw:
        _echo(f"  CPU: {hw.cpu_name} ({hw.cpu_cores}C/{hw.cpu_threads}T, {hw.memory_gb:.1f} GB)")
        _echo(f"  GPU: {hw.gpu_name or 'none'}")
        _echo(f"  NPU: {hw.npu_name or 'none'}")
    if status.backends:
        _echo("  Backends:")
        for item in status.backends:
            mark = "installed" if item.installed else item.status
            _echo(f"    {item.name}: {mark} {item.version}".rstrip())
    if status.error_code:
        _echo(f"  Error [{status.error_code}]: {status.error_message}")


@engine.command(name="use")
@click.argument("backend", type=click.Choice(["auto", "cpu", "gpu", "npu"]))
def engine_use_cmd(backend: str) -> None:
    """Switch the engine backend (auto/cpu/gpu/npu) and load it.

    This is a one-shot switch for the current command. To make it persistent,
    set ``engine.hardware`` in settings.yaml or use Settings -> AI Engine.

    Usage: maya engine use npu
    """
    manager = _engine_manager()
    _echo(f"Switching engine to {backend} ...")
    status = manager.switch(backend)
    _echo(f"  Selected: {status.selected or '-'} ({status.device or '-'})")
    _echo(f"  Model: {status.model or '-'}")
    _echo(f"  Ready: {status.ready}")
    if status.fallback_from:
        _echo(f"  Fallback from: {status.fallback_from}")
    if status.error_code:
        raise click.ClickException(
            f"{status.error_message or status.error_code}"
        )
    _echo("Done. (one-shot; set engine.hardware to persist)")


@engine.command(name="bench")
@click.option("--runs", default=3, show_default=True, help="Chat probe runs.")
@click.option(
    "--hardware",
    type=click.Choice(["auto", "cpu", "gpu", "npu"]),
    default=None,
    help="Benchmark a specific backend without changing settings.",
)
def engine_bench_cmd(runs: int, hardware: str | None) -> None:
    """Time short chat probes on the current backend.

    Usage: maya engine bench --runs 3 --hardware npu
    """
    import time

    manager = _engine_manager(hardware)
    status = manager.ensure_ready()
    if not status.ready:
        raise click.ClickException(status.error_message or "engine is not ready")
    _echo(f"Benchmarking {status.model} on {status.device} ({runs} runs)...")
    client = manager.client
    times: list[float] = []
    for index in range(runs):
        start = time.perf_counter()
        reply = client.probe_chat(status.model)
        elapsed = time.perf_counter() - start
        times.append(elapsed)
        _echo(f"  run {index + 1}: {elapsed:.2f}s — {reply.strip()[:40]!r}")
    best = min(times)
    avg = sum(times) / len(times)
    _echo(f"  best: {best:.2f}s  avg: {avg:.2f}s")


if __name__ == "__main__":
    main()
