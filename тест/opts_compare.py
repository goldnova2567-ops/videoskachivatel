"""Сравнение: opts как в Downloader.run vs opts как в probe — где теряются hooks."""
import time
from pathlib import Path
import yt_dlp

OUT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\out3")
OUT.mkdir(exist_ok=True)
URL = "https://vk.com/video-114734479_456244958"
res = []

for label, extra in [
    ("plain", {}),
    ("overwrite_only", {"overwrite_files": True}),
    ("no_progress_only", {"no_progress": True}),
    ("noprogress_only", {"noprogress": True}),
    ("full_app", {"no_progress": True, "overwrite_files": True, "merge_output_format": "mp4",
                  "timeout": 20, "retries": 2, "ffmpeg_location": "C:\\Users\\Dimon\\AppData\\Local\\Programs\\Python\\Python312\\Lib\\site-packages\\imageio_ffmpeg\\binaries\\ffmpeg-win-x86_64-v9.0.2.exe"}),
]:
    events = []

    def hook(d):
        events.append(("dl", d.get("status")))

    def pp(d):
        events.append(("pp", d.get("postprocessor"), d.get("status")))

    opts = {
        "format": "bestvideo[height<=480]+bestaudio/best[height<=480]",
        "outtmpl": str(OUT / f"%(id)s_{label}.%(ext)s"),
        "progress_hooks": [hook],
        "postprocessor_hooks": [pp],
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }
    opts.update(extra)
    t0 = time.time()
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(URL, download=True)
        res.append((label, time.time() - t0, len(events), events[:3], events[-2:]))
    except Exception as exc:
        res.append((label, time.time() - t0, "error", str(exc)[:120]))

Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\opts_compare.txt").write_text(
    "\n".join(repr(r) for r in res), encoding="utf-8"
)
print("ok")
