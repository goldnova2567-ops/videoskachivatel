"""Проверка тем и масштаба: снимки окна и окна настроек для каждого варианта."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import App
from window_shot import render_window

OUT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест")
URL = "https://vk.com/video-114734479_456244958"

app = App()
app.root.update()
app.url_var.set(URL)
app.check()
deadline = time.time() + 40
while app.preview is None and time.time() < deadline:
    app.root.update()
    time.sleep(0.15)


def shoot(name: str) -> None:
    for _ in range(15):
        app.root.update()
    app.root.update_idletasks()
    w, h = app.root.winfo_width(), app.root.winfo_height()
    render_window(app.root.winfo_id(), w, h, str(OUT / f"theme_{name}.png"))
    print(f"{name}: {w}x{h}")


def shoot_settings(name: str) -> None:
    win = app.settings_window
    if win is None or not win.winfo_exists():
        print(f"settings {name}: окно не открыто")
        return
    for _ in range(60):
        app.root.update()
        win.update()
    time.sleep(0.5)
    for _ in range(40):
        app.root.update()
    w, h = win.winfo_width(), win.winfo_height()
    render_window(win.winfo_id(), w, h, str(OUT / f"settings_{name}.png"))
    print(f"settings_{name}: {w}x{h}")


shoot("хайп")
app.open_settings()
time.sleep(2)
shoot_settings("хайп")

for theme in ("Космос", "Светлая"):
    app.set_theme(theme)
    time.sleep(1)
    for _ in range(40):
        app.root.update()
    shoot(theme.lower())
    shoot_settings(theme.lower())

app.set_theme("Хайп")
app.set_scale(1.3)
time.sleep(0.4)
for _ in range(20):
    app.root.update()
shoot("хайп_130")

app.set_theme("Космос")
app.set_scale(1.2)
time.sleep(0.4)
for _ in range(20):
    app.root.update()
shoot("космос_120")

app.set_theme("Хайп")
app.set_scale(1.0)
print("тема:", app.theme, "масштаб:", app.scale)
app.root.destroy()
