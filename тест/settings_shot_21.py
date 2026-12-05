"""Снимки окна настроек 2.1 и окна «О программе» (запуск из исходников)."""
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import App
from window_shot import render_window

SHOT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\shots")
SHOT.mkdir(exist_ok=True)


def shot(widget, name: str) -> None:
    for _ in range(30):
        widget.update()
        time.sleep(0.05)
    render_window(widget.winfo_id(), widget.winfo_width(), widget.winfo_height(), str(SHOT / name))
    print(f"{name}: {widget.winfo_width()}x{widget.winfo_height()}")


app = App()
app.root.update()

# 1) обычный вид главного окна (логи скрыты)
shot(app.root, "main_2.1_logs_off.png")

# 2) окно настроек
app.open_settings()
time.sleep(0.8)
win = getattr(app, "settings_window", None)
if win is not None:
    shot(win, "settings_2.1.png")
    print("галочка логов:", app.logs_check.get(), "| галочка очереди:", app.queue_check.get())

# 3) «О программе»
app.show_about()
time.sleep(0.8)
about = getattr(app, "about_window", None)
if about is not None:
    shot(about, "about_2.1.png")
    print("текст:", app.about_label.cget("text")[:80].replace("\n", " "))

app.root.destroy()
