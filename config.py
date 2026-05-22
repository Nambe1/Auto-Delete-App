import json
import os
import sys
from pathlib import Path

def _get_appdata_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "AppAutoDelete"
    return Path.home() / "AppData" / "Roaming" / "AppAutoDelete"

CONFIG_DIR = _get_appdata_dir()
CONFIG_FILE = CONFIG_DIR / "config.json"


def get_default_config() -> dict:
    return {
        "folder_path": None,
        "target_datetime": None,
        "registered_startup": False,
        "open_on_startup": True,
        "auto_delete_on_time": False,
    }


def load_config() -> dict:
    defaults = get_default_config()
    if not CONFIG_FILE.exists():
        return defaults
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Merge with defaults to handle missing keys
        for key, val in defaults.items():
            if key not in data:
                data[key] = val
        return data
    except Exception as e:
        print(f"[config] Failed to load config: {e}", file=sys.stderr)
        return defaults


def save_config(data: dict) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        tmp_file = CONFIG_FILE.with_suffix(".tmp")
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        tmp_file.replace(CONFIG_FILE)
    except Exception as e:
        print(f"[config] Failed to save config: {e}", file=sys.stderr)


def clear_schedule(data: dict) -> dict:
    data["folder_path"] = None
    data["target_datetime"] = None
    save_config(data)
    return data
