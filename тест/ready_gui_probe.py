"""Проверка зелёного трекера готовности в GUI: снимает текст и заполнение бара каждые 0.2 с."""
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

URL = "https://vk.com/video-114734479_456244958"
OUT = r"F:\AI\12-Приложения\Видеоскачиватель\тест\out_ready"
SHOT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\shots")
SHOT.mkdir(exist_ok=True)

app = App()
app.root.update()
app.out_var.set(OUT)
app.cookies_var.set("не нужны")
app.url_var.set(URL)

app.check()
deadline = time.time() + 40
while app.preview is None and time.time() < deadline:
    app.root.update()
    time.sleep(0.2)

best = max(app.options, key=lambda o: o.get("bytes") or 0)
app.select_option(best)
print("выбран:", best["label"], "fmt:", best["fmt"])
app.start()

seen = []
snap_saved = 0
for i in range(120):
    app.root.update()
    time.sleep(0.2)
    text = app.ready_label.cget("text")
    value = getattr(app, "ready_value", 0.0)
    merge = app.merge_label.cget("text")
    seen.append((i, round(value * 100, 1), text, merge))
    if i % 6 == 3 and snap_saved < 4:
        render_window(app.root.winfo_id(), app.root.winfo_width(), app.root.winfo_height(),
                      str(SHOT / f"ready_{snap_saved:02d}.png"))
        snap_saved += 1
    if "Сохранено" in app.status_label.cget("text") or "не завершилось" in app.status_label.cget("text"):
        break

print("старт:", seen[0])
for row in seen:
    print(f"{row[0]:>3} {row[1]:>6}% {row[2]} | {row[3]}")
print("итог:", app.status_label.cget("text"))
app.root.destroy()
