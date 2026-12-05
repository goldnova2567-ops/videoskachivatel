"""Снимает окно настроек: проверяет ссылку на лог и работу open_log."""
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app as app_module
from app import App, DATA_DIR
from window_shot import render_window

SHOT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\shots")
SHOT.mkdir(exist_ok=True)

opened = []


def fake_startfile(path):
    opened.append(path)


app_module.os.startfile = fake_startfile

app = App()
app.root.update()
app.open_settings()
app.root.update()
time.sleep(0.6)
app.root.update()

win = getattr(app, "settings_window", None)
if win is not None:
    render_window(win.winfo_id(), win.winfo_width(), win.winfo_height(), str(SHOT / "settings.png"))
    print("окно настроек:", win.winfo_width(), win.winfo_height())

app.open_log()
print("open_log открыл:", opened)
print("ссылка:", app.log_link.cget("text"))
print("лог существует:", (DATA_DIR / "log.txt").exists())
app.root.destroy()
