import ctypes
import os
import shutil
import stat
import sys
from datetime import datetime
from pathlib import Path

from config import clear_schedule, save_config


def check_and_delete(config: dict) -> dict:
    folder = config.get("folder_path")
    dt_str = config.get("target_datetime")

    if not folder or not dt_str:
        return config

    try:
        target_dt = datetime.fromisoformat(dt_str)
    except (ValueError, TypeError) as e:
        print(f"[deleter] Invalid datetime in config: {e}", file=sys.stderr)
        return config

    now = datetime.now()
    if now >= target_dt:
        _delete_folder(folder, config)
        config = clear_schedule(config)

    return config


def _own_exe_path() -> Path | None:
    try:
        return Path(sys.executable).resolve()
    except Exception:
        return None


def _is_inside_folder(folder: Path, target: Path) -> bool:
    try:
        target.resolve().relative_to(folder.resolve())
        return True
    except ValueError:
        return False


def _kill_processes_in_folder(folder_path: str) -> None:
    """Kill all processes with open files or exe inside folder, except this app."""
    try:
        import psutil
    except ImportError:
        return

    folder = Path(folder_path).resolve()
    own_pid = os.getpid()
    own_exe = _own_exe_path()

    for proc in psutil.process_iter(["pid", "name"]):
        try:
            if proc.pid == own_pid:
                continue

            try:
                exe = Path(proc.exe()).resolve()
                if own_exe and exe == own_exe:
                    continue
            except Exception:
                exe = None

            killed = False

            if exe and _is_inside_folder(folder, exe):
                proc.kill()
                killed = True

            if not killed:
                for f in proc.open_files():
                    try:
                        if _is_inside_folder(folder, Path(f.path)):
                            proc.kill()
                            killed = True
                            break
                    except Exception:
                        continue

        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue


def _schedule_delete_on_reboot(path: str) -> None:
    """Schedule a file/folder to be deleted on next Windows reboot via MoveFileExW."""
    try:
        MOVEFILE_DELAY_UNTIL_REBOOT = 0x4
        ctypes.windll.kernel32.MoveFileExW(str(path), None, MOVEFILE_DELAY_UNTIL_REBOOT)
    except Exception as e:
        print(f"[deleter] Failed to schedule reboot-delete for {path}: {e}", file=sys.stderr)


def _unregister_startup() -> None:
    """Remove app from Windows startup registry."""
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        )
        try:
            winreg.DeleteValue(key, "AppAutoDelete")
        except FileNotFoundError:
            pass
        winreg.CloseKey(key)
    except Exception as e:
        print(f"[deleter] Failed to unregister startup: {e}", file=sys.stderr)


def _delete_folder(folder_path: str, config: dict) -> None:
    path = Path(folder_path).resolve()
    if not path.exists():
        return

    own_exe = _own_exe_path()
    app_is_inside = own_exe is not None and _is_inside_folder(path, own_exe)

    # Kill other processes first
    _kill_processes_in_folder(folder_path)

    if not app_is_inside:
        # Normal case: delete everything
        try:
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path, onerror=_handle_rm_error)
            else:
                try:
                    os.chmod(folder_path, stat.S_IWRITE)
                except Exception:
                    pass
                path.unlink(missing_ok=True)
        except Exception as e:
            print(f"[deleter] Failed to delete {folder_path}: {e}", file=sys.stderr)
    else:
        # App exe is inside the folder:
        # 1. Delete everything except own exe (and its ancestor dirs within folder)
        _delete_contents_except_self(path, own_exe)
        # 2. Schedule own exe + folder for deletion on next reboot
        _schedule_delete_on_reboot(str(own_exe))
        _schedule_delete_on_reboot(str(path))
        # 3. Disable startup so app doesn't run again after reboot
        _unregister_startup()
        config["open_on_startup"] = False
        config["registered_startup"] = False
        save_config(config)


def _delete_contents_except_self(folder: Path, own_exe: Path) -> None:
    """Delete all contents of folder recursively, skipping own_exe and its ancestor dirs."""
    preserved = set()
    p = own_exe.resolve()
    while True:
        preserved.add(p)
        if p.parent == folder.resolve() or p.parent == p:
            break
        p = p.parent

    for item in list(folder.iterdir()):
        item_resolved = item.resolve()
        if item_resolved in preserved:
            if item.is_dir():
                _delete_contents_except_self(item, own_exe)
        else:
            try:
                if item.is_dir() and not item.is_symlink():
                    shutil.rmtree(item, onerror=_handle_rm_error)
                else:
                    try:
                        os.chmod(item, stat.S_IWRITE)
                    except Exception:
                        pass
                    item.unlink(missing_ok=True)
            except Exception as e:
                print(f"[deleter] Could not delete {item}: {e}", file=sys.stderr)


def _handle_rm_error(func, path, exc_info):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception:
        pass
