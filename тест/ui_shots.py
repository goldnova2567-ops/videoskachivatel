"""Снимки окна и настроек для каждой темы и масштаба."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import App, load_config, save_config
from window_shot import render_window

SHOT_DIR = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\shots")
SHOT_DIR.mkdir(exist_ok=True)
report = []

for theme in ("Хайп", "Космос", "Светлая"):
    for scale in (1.0, 1.3):
        cfg = load_config()
        cfg["theme"] = theme
        cfg["scale"] = scale
        save_config(cfg)

        app = App()
        app.root.update()
        time.sleep(0.8)
        app.root.update()
        geo = app.root.geometry().split("+")[0]
        w, h = (int(v) for v in geo.split("x")) if geo else app.window_size()
        render_window(app.root.winfo_id(), w, h, str(SHOT_DIR / f"{theme}_{scale}x_main.png"))

        app.open_settings()
        for _ in range(10):
            app.settings_window.update()
            time.sleep(0.1)
        geo = app.settings_window.geometry().split("+")[0]
        sw, sh = (int(v) for v in geo.split("x"))
        render_window(app.settings_window.winfo_id(), sw, sh, str(SHOT_DIR / f"{theme}_{scale}x_settings.png"))

        report.append(f"{theme} {scale}: окно {w}x{h}, настройки {sw}x{sh}")
        app.root.destroy()

Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\ui_shots_report.txt").write_text(
    "\n".join(report), encoding="utf-8"
)
print("ok")
