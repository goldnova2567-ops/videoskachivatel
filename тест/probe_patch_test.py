"""Проверка совместимости: подмена app.probe (как в gui_final_test.py) должна влиять на App.check,
и options должны появиться без сети."""
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
from app import App


def fake_probe(url, source, cookie_file, playlist):
    return {
        "kind": "video", "id": "test123", "title": "Тестовое видео", "count": 1,
        "thumbnail": None, "duration": 125, "uploader": "канал", "upload_date": "20240101",
        "view_count": 5, "formats": [
            {"format_id": "137", "height": 1080, "ext": "mp4", "vcodec": "avc1", "acodec": "none", "filesize": 9_000_000},
            {"format_id": "140", "height": 1080, "ext": "m4a", "vcodec": "none", "acodec": "mp4a", "filesize": 3_000_000},
        ],
    }


app.probe = fake_probe
a = App()
a.root.update()
a.url_var.set("https://vk.com/video-114734479_456244958")
a.check()
deadline = time.time() + 6
while a.preview is None and time.time() < deadline:
    a.root.update()
    time.sleep(0.1)

print("подмена app.probe сработала:", a.preview is not None)
print("варианты качества:", [o["label"] for o in a.options])
print("статус:", a.status_label.cget("text"))
assert a.preview is not None and a.options
a.root.destroy()
print("СОВМЕСТИМОСТЬ ОК")
