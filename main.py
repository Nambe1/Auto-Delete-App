import ctypes
import os
import sys
import threading
from datetime import datetime

from config import load_config, save_config, clear_schedule
from deleter import check_and_delete, _delete_folder, _unregister_startup
from settings import open_settings_window
from tray import TrayApp

APP_NAME = "AppAutoDelete"
_MUTEX_NAME = "AppAutoDelete_SingleInstance"


def _ensure_single_instance() -> bool:
    mutex = ctypes.windll.kernel32.CreateMutexW(None, True, _MUTEX_NAME)
    last_error = ctypes.windll.kernel32.GetLastError()
    ERROR_ALREADY_EXISTS = 183
    if last_error == ERROR_ALREADY_EXISTS:
        return False
    return True


def _get_exe_path() -> str:
    if getattr(sys, "frozen", False):
        return sys.executable
    return os.path.abspath(sys.argv[0])


def register_startup() -> None:
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        )
        exe_path = _get_exe_path()
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{exe_path}"')
        winreg.CloseKey(key)
    except Exception as e:
        print(f"[main] Failed to register startup: {e}", file=sys.stderr)


def _start_timer_thread(tray: TrayApp) -> threading.Thread:
    """Start background timer — checks every 60s, deletes when time reached."""
    _deleting = threading.Event()

    def timer_loop():
        while not tray.exit_event.wait(timeout=60):
            cfg = load_config()

            # Stop if user unticked the option
            if not cfg.get("auto_delete_on_time"):
                break

            folder = cfg.get("folder_path")
            dt_str = cfg.get("target_datetime")
            if not folder or not dt_str:
                continue

            try:
                target_dt = datetime.fromisoformat(dt_str)
            except Exception:
                continue

            if datetime.now() >= target_dt and not _deleting.is_set():
                _deleting.set()
                _delete_folder(folder, cfg)
                clear_schedule(cfg)
                tray.deletion_done_event.set()
                break

    t = threading.Thread(target=timer_loop, daemon=True)
    t.start()
    return t


def _maybe_start_timer(tray: TrayApp, config: dict) -> threading.Thread | None:
    """Start timer thread if conditions are met, else return None."""
    if config.get("auto_delete_on_time") and config.get("folder_path"):
        return _start_timer_thread(tray)
    return None


def main():
    if not _ensure_single_instance():
        sys.exit(0)

    config = load_config()

    # First-run: register startup
    if not config.get("registered_startup"):
        register_startup()
        config["registered_startup"] = True
        config["open_on_startup"] = True
        save_config(config)

    # One-time startup deletion check
    config = check_and_delete(config)

    # Create tray app
    tray = TrayApp(
        config=config,
        on_settings_requested=lambda: None,
        on_exit=lambda: None,
    )
    tray.run_detached()

    # Start background timer if enabled
    timer_thread = _maybe_start_timer(tray, config)

    # Main thread loop
    while not tray.exit_event.is_set():
        # Timer finished deletion — reload config
        if tray.deletion_done_event.is_set():
            tray.deletion_done_event.clear()
            config = load_config()
            tray.update_config(config)

        # Settings window request
        fired = tray.settings_event.wait(timeout=0.2)
        if fired and not tray.exit_event.is_set():
            tray.settings_event.clear()
            tray.set_settings_open(True)

            prev_auto = config.get("auto_delete_on_time", False)

            def on_save(new_config):
                tray.update_config(new_config)

            open_settings_window(config, on_save)
            config = tray._config
            tray.set_settings_open(False)

            new_auto = config.get("auto_delete_on_time", False)

            # Tick: always start a fresh timer (handles: off→on, or re-save while already on)
            if new_auto and config.get("folder_path"):
                # If old thread still alive it will stop itself on next tick (sees flag=False was set
                # momentarily or just exits naturally); start fresh unconditionally
                timer_thread = _start_timer_thread(tray)
            elif not new_auto:
                # Untick: old thread stops on its own next tick; no new thread
                timer_thread = None

    tray.stop()
    sys.exit(0)


if __name__ == "__main__":
    main()
