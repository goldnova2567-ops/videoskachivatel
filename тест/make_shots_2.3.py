"""Снимки интерфейса 2.3: окно настроек по разделам и диалог «О программе».

Кадр берётся через PrintWindow; окно может ещё не быть отрисовано, поэтому
каждый снимок повторяется, пока картинка не перестанет быть чёрной.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "тест"))

from PIL import Image

from app import App
from window_shot import render_window

OUT = ROOT / "скриншоты"
OUT.mkdir(exist_ok=True)

cfg = ROOT / "data" / "config.json"
backup = cfg.read_text(encoding="utf-8") if cfg.exists() else None

app = App()
app.root.update_idletasks()
app.open_settings()


def shot(window, name: str) -> bool:
    for attempt in range(6):
        for _ in range(20):
            window.update()
            window.update_idletasks()
            time.sleep(0.05)
        w, h = window.winfo_width(), window.winfo_height()
        render_window(window.winfo_id(), w, h, str(OUT / name))
        img = Image.open(OUT / name)
        extrema = img.convert("RGB").getextrema()
        if extrema[0] != extrema[1]:
            print(f"ok   {name}  {w}x{h} (попытка {attempt + 1})")
            return True
        time.sleep(0.8)
    print(f"fail {name}")
    return False


for section, name in [
    ("Внешний вид", "settings_appearance_2.3.png"),
    ("История", "settings_history_2.3.png"),
    ("Очередь", "settings_queue_2.3.png"),
    ("Трафик", "settings_traffic_2.3.png"),
    ("Обновление", "settings_update_2.3.png"),
    ("Установка", "settings_install_2.3.png"),
    ("О программе", "settings_about_2.3.png"),
]:
    app.section_bar.set(section)
    app.set_section(section)
    shot(app.settings_window, name)

app.show_about()
time.sleep(1.5)
shot(app.about_window, "about_2.3.png")

app.root.destroy()

if backup is not None:
    cfg.write_text(backup, encoding="utf-8")
print("готово")
