"""Проверка трекера готовности в GUI: качаем видео и снимаем окно в моменты скачивания и склейки."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import App
from window_shot import render_window

URL = "https://vk.com/video-114734479_456244958"
OUT = r"F:\AI\12-Приложения\Видеоскачиватель\тест\out_gui"
SHOT_DIR = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\shots")
SHOT_DIR.mkdir(exist_ok=True)

report = []


def snap(name):
    app.root.update_idletasks()
    render_window(app.root.winfo_id(), app.root.winfo_width(), app.root.winfo_height(),
                  str(SHOT_DIR / name))
    report.append(f"{name}: ready={app.ready_label.cget('text')} speed={app.speed_label.cget('text')} merge={app.merge_label.cget('text')}")


app = App()
app.root.update()
app.out_var.set(OUT)
app.cookies_var.set("не нужны")
app.url_var.set(URL)
snap("00_start.png")

app.check()
deadline = time.time() + 45
while app.preview is None and time.time() < deadline:
    app.root.update()
    time.sleep(0.2)
snap("01_checked.png")

if not app.options:
    print("варианты не появились")
    sys.exit(1)

# выбираем 720p, если есть
choice = next((o for o in app.options if "720" in o["label"]), app.options[0])
app.select_option(choice)
snap("02_selected.png")

app.start()
for i in range(30):
    app.root.update()
    time.sleep(0.6)
    snap(f"10_progress_{i:02d}.png")
    if app.merge_label.cget("text") and "собран" in app.merge_label.cget("text"):
        break

snap("20_final.png")
app.root.update()
time.sleep(0.5)
snap("21_final_after.png")
app.root.destroy()

Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\gui_tracker_report.txt").write_text(
    "\n".join(report), encoding="utf-8"
)
print("готово")
