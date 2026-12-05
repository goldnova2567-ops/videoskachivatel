"""Авто-тест нового интерфейса: проверить ссылку, увидеть варианты, скачать выбранное."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import App

URLS = [
    "https://www.youtube.com/watch?v=jNQXAC9IVRw",
    "https://vk.com/video-114734479_456244958",
    "https://vimeo.com/1250129678",
]

app = App()
app.root.update()

for url in URLS:
    app.preview = None
    app.options = []
    app.url_var.set(url)
    app.check()
    deadline = time.time() + 40
    while app.preview is None and time.time() < deadline:
        app.root.update()
        time.sleep(0.15)

    if app.preview is None:
        print(f"FAIL probe: {url}")
        continue

    title = app.meta_title.cget("text")
    details = app.meta_details.cget("text")
    thumb = app.thumb_label.cget("image") is not None
    print(f"OK {url} :: {title} :: preview thumb={thumb} :: options={len(app.options)}")
    for opt in app.options[:4]:
        print(f"   {opt['label']} | {opt['note']} | fmt={opt['fmt']}")

    if url.startswith("https://www.youtube.com/watch?v=jNQXAC9IVRw"):
        target = next((o for o in app.options if o["label"].startswith("144p")), app.options[-1])
        app.select_option(target)
        app.out_var.set(str(Path(r"F:\AI\12-Приложения\Видеоскачиватель\Скачанное")))
        app.root.update_idletasks()
        app.start()
        deadline = time.time() + 60
        while app.download_btn.cget("state") == "disabled" and time.time() < deadline:
            app.root.update()
            time.sleep(0.2)
        print(f"   download status: {app.status_label.cget('text')}")

    app.root.update()
    time.sleep(0.5)

from PIL import ImageGrab

app.root.update_idletasks()
width = app.root.winfo_width()
height = app.root.winfo_height()
x = app.root.winfo_x()
y = app.root.winfo_y()
bbox = (x, y, x + width, y + height)
shot = ImageGrab.grab(bbox=bbox)
shot.save(r"F:\AI\12-Приложения\Видеоскачиватель\тест\gui_window.png")
print(f"screen saved {bbox}")
app.root.destroy()
