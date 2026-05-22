import threading

import pystray
from PIL import Image, ImageDraw


def _create_icon_image() -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Dark background circle
    draw.ellipse([2, 2, 62, 62], fill=(30, 30, 30, 255))
    # Red foreground circle
    draw.ellipse([10, 10, 54, 54], fill=(220, 50, 50, 255))
    return img


class TrayApp:
    def __init__(self, config: dict, on_settings_requested, on_exit):
        self._config = config
        self._on_settings_requested = on_settings_requested
        self._on_exit = on_exit
        self._icon = None
        self._settings_open = False
        self.settings_event = threading.Event()
        self.exit_event = threading.Event()
        self.deletion_done_event = threading.Event()

    def _menu_settings(self, icon, item):
        if not self._settings_open:
            self.settings_event.set()

    def _menu_exit(self, icon, item):
        self._on_exit()
        self.exit_event.set()
        icon.stop()

    def update_config(self, new_config: dict):
        self._config = new_config

    def set_settings_open(self, value: bool):
        self._settings_open = value

    def run_detached(self):
        img = _create_icon_image()
        menu = pystray.Menu(
            pystray.MenuItem("Settings", self._menu_settings),
            pystray.MenuItem("Exit", self._menu_exit),
        )
        self._icon = pystray.Icon("AppAutoDelete", img, "AppAutoDelete", menu)
        t = threading.Thread(target=self._icon.run, daemon=True)
        t.start()

    def stop(self):
        if self._icon:
            try:
                self._icon.stop()
            except Exception:
                pass
