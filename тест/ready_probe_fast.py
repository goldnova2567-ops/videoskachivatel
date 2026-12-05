"""Быстрая проверка трекера готовности: снимает состояние каждые 50 мс во время реального скачивания."""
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
OUT = r"F:\AI\12-Приложения\Видеоскачиватель\тест\out_ready2"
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
app.start()
start = time.time()

samples = []
snaps = 0
end = time.time() + 60
while time.time() < end:
    app.root.update()
    text = app.ready_label.cget("text")
    value = getattr(app, "ready_value", 0.0)
    merge = app.merge_label.cget("text")
    if not samples or samples[-1][1] != text:
        samples.append((round(time.time() - start, 2), round(value * 100, 1), text, merge))
        if 0 < value < 0.99 and snaps < 3:
            render_window(app.root.winfo_id(), app.root.winfo_width(), app.root.winfo_height(),
                          str(SHOT / f"ready_partial_{snaps}.png"))
            snaps += 1
    status = app.status_label.cget("text")
    if "Сохранено" in status or "не завершилось" in status or "Ошибка" in status:
        break

print("выбран:", best["label"])
for t, pct, text, merge in samples:
    print(f"{t:>6}с {pct:>6}% {text} | {merge}")
print("итог:", app.status_label.cget("text"))
app.root.destroy()
