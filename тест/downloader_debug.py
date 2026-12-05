"""Прямой вызов Downloader из app.py: видно, какие hooks срабатывают."""
import sys
from pathlib import Path

sys.path.insert(0, r"F:\AI\12-Приложения\Видеоскачиватель")
import app

out = r"F:\AI\12-Приложения\Видеоскачиватель\тест\out2"
Path(out).mkdir(exist_ok=True)
lines = []


def emit(msg):
    lines.append(str(msg))


ffmpeg = app.find_ffmpeg()
emit(f"ffmpeg: {ffmpeg}")
emit(f"fmt: {app.resolve_quality('480')}")

dl = app.Downloader(
    out, app.resolve_quality("480"), False, "mp4", False, "не нужны", "",
    lambda m: emit(f"LOG:  {m}"),
    lambda p, t: emit(f"PROG: {p} {t}"),
    lambda p, t: emit(f"READY: {p} {t}"),
    lambda s, t: emit(f"MERGE: {s} {t}"),
    1,
)
try:
    path = dl.run("https://vk.com/video-114734479_456244958")
    emit(f"result: {path}")
except Exception as exc:
    emit(f"error: {exc}")
emit(f"done_items: {dl.done_items}")
emit(f"streams: {sorted(dl.done_streams)}")
for p in sorted(Path(out).iterdir()):
    emit(f"file: {p.name} {p.stat().st_size}")

Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\downloader_debug.txt").write_text(
    "\n".join(lines), encoding="utf-8"
)
print("ok")
