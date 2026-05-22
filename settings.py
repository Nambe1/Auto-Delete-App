import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import datetime

from config import save_config


def open_settings_window(config: dict, on_save_callback) -> None:
    root = tk.Tk()
    root.title("AppAutoDelete - Settings")
    root.resizable(False, False)
    root.attributes("-topmost", True)

    # Center window
    root.update_idletasks()
    w, h = 520, 340
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")

    pad = {"padx": 10, "pady": 5}

    # --- Folder section ---
    folder_frame = ttk.LabelFrame(root, text="Folder to delete")
    folder_frame.pack(fill="x", padx=12, pady=(12, 4))

    folder_var = tk.StringVar(value=config.get("folder_path") or "")
    folder_entry = ttk.Entry(folder_frame, textvariable=folder_var, width=42)
    folder_entry.grid(row=0, column=0, padx=(8, 4), pady=8)

    def browse():
        path = filedialog.askdirectory(title="Select folder to delete")
        if path:
            folder_var.set(path)

    ttk.Button(folder_frame, text="Browse", command=browse).grid(row=0, column=1, padx=(0, 8), pady=8)

    # --- Datetime section ---
    dt_frame = ttk.LabelFrame(root, text="Delete at (date & time)")
    dt_frame.pack(fill="x", padx=12, pady=4)

    # Parse existing datetime
    initial_dt = None
    dt_str = config.get("target_datetime")
    if dt_str:
        try:
            initial_dt = datetime.fromisoformat(dt_str)
        except Exception:
            pass
    if initial_dt is None:
        initial_dt = datetime.now().replace(second=0, microsecond=0)

    year_var   = tk.StringVar(value=str(initial_dt.year))
    month_var  = tk.StringVar(value=str(initial_dt.month))
    day_var    = tk.StringVar(value=str(initial_dt.day))
    hour_var   = tk.StringVar(value=str(initial_dt.hour))
    minute_var = tk.StringVar(value=str(initial_dt.minute))

    labels = ["Minute", "Hour", "Day", "Month", "Year"]
    vars_  = [minute_var, hour_var, day_var, month_var, year_var]
    ranges = [(0, 59), (0, 23), (1, 31), (1, 12), (2024, 2099)]
    widths = [5, 5, 5, 5, 7]

    for col, (label, var, (mn, mx), w) in enumerate(zip(labels, vars_, ranges, widths)):
        ttk.Label(dt_frame, text=label).grid(row=0, column=col * 2, padx=(8 if col == 0 else 6, 2), pady=6)
        sb = ttk.Spinbox(dt_frame, from_=mn, to=mx, textvariable=var, width=w, wrap=True)
        sb.grid(row=0, column=col * 2 + 1, padx=(0, 6), pady=6)

    # --- Options section ---
    options_frame = ttk.LabelFrame(root, text="Options")
    options_frame.pack(fill="x", padx=12, pady=4)

    open_on_startup_var = tk.BooleanVar(value=config.get("open_on_startup", True))
    ttk.Checkbutton(
        options_frame,
        text="Open on startup (run automatically when Windows starts)",
        variable=open_on_startup_var,
    ).pack(anchor="w", padx=8, pady=(6, 2))

    auto_delete_var = tk.BooleanVar(value=config.get("auto_delete_on_time", False))
    ttk.Checkbutton(
        options_frame,
        text="Delete immediately when time is reached (no restart needed)",
        variable=auto_delete_var,
    ).pack(anchor="w", padx=8, pady=(2, 6))

    # --- Buttons ---
    btn_frame = ttk.Frame(root)
    btn_frame.pack(pady=10)

    def on_save():
        folder = folder_var.get().strip()

        new_config = dict(config)
        new_config["open_on_startup"] = open_on_startup_var.get()
        new_config["auto_delete_on_time"] = auto_delete_var.get()

        if folder:
            # Validate datetime only when a folder is selected
            try:
                y = int(year_var.get())
                mo = int(month_var.get())
                d = int(day_var.get())
                h = int(hour_var.get())
                mi = int(minute_var.get())
                target_dt = datetime(y, mo, d, h, mi, 0)
            except ValueError as e:
                messagebox.showerror("Error", f"Invalid date/time: {e}", parent=root)
                return

            if target_dt <= datetime.now():
                if not messagebox.askyesno(
                    "Warning",
                    "The selected time is already past. The folder will be deleted on the next Windows startup.\nProceed?",
                    parent=root,
                ):
                    return

            new_config["folder_path"] = folder
            new_config["target_datetime"] = target_dt.isoformat()
        else:
            # No folder selected — clear schedule, only save options
            new_config["folder_path"] = None
            new_config["target_datetime"] = None

        # Update startup registry
        _apply_startup(new_config["open_on_startup"])

        save_config(new_config)
        on_save_callback(new_config)
        root.destroy()

    def on_cancel():
        root.destroy()

    ttk.Button(btn_frame, text="Save", command=on_save, width=10).pack(side="left", padx=8)
    ttk.Button(btn_frame, text="Cancel", command=on_cancel, width=10).pack(side="left", padx=8)

    root.protocol("WM_DELETE_WINDOW", on_cancel)
    root.mainloop()


def _apply_startup(enable: bool) -> None:
    try:
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        app_name = "AppAutoDelete"
        exe_path = _get_exe_path()

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            key_path,
            0,
            winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE,
        )
        if enable:
            winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, f'"{exe_path}"')
        else:
            try:
                winreg.DeleteValue(key, app_name)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except Exception as e:
        print(f"[settings] Failed to update startup registry: {e}", file=sys.stderr)


def _get_exe_path() -> str:
    if getattr(sys, "frozen", False):
        return sys.executable
    return __import__("os").path.abspath(sys.argv[0])
