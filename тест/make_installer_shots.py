"""Скриншоты: окно установщика и раздел «Установка» в настройках."""
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from PIL import ImageGrab
from setup_app import Installer
from gui.app import App


def brightness(image) -> float:
    return sum(channel for channel in image.convert("L").getextrema()) / 2


def shot(window, name: str) -> None:
    window.attributes("-topmost", True)
    window.lift()
    for attempt in range(10):
        window.update()
        time.sleep(0.4)
        x, y = window.winfo_x(), window.winfo_y()
        w, h = window.winfo_width(), window.winfo_height()
        image = ImageGrab.grab(bbox=(x, y, x + w, y + h))
        if brightness(image) > 60:
            out = ROOT / "скриншоты" / name
            image.save(out)
            print(f"saved: {out} {w}x{h} (попытка {attempt + 1})")
            return
        print(f"кадр тёмный, попытка {attempt + 1}")
    print(f"не удалось снять {name}")


inst = Installer()
shot(inst.root, "installer_2.2.png")
inst.root.destroy()

app = App()
app.open_settings()
app.render_section("Установка")
shot(app.settings_window, "settings_install_2.2.png")
app.root.destroy()
