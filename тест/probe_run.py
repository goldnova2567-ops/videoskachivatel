"""Диагностика: действительно ли yt-dlp скачивает файл и вызываются ли hooks."""
import json
import sys
import time
from pathlib import Path

import yt_dlp

OUT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\out")
URL = "https://vk.com/video-114734479_456244958"
lines = []


def log(msg):
    lines.append(f"{time.strftime('%H:%M:%S')}  {msg}")


events = []


def hook(d):
    events.append(("dl", d.get("status"), d.get("filename"), d.get("downloaded_bytes"),
                   d.get("total_bytes") or d.get("total_file_size") or d.get("total_bytes_estimate")))


def pp(d):
    events.append(("pp", d.get("postprocessor"), d.get("status")))


import imageio_ffmpeg

opts = {
    "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
    "format": "bestvideo[height<=480]+bestaudio/best[height<=480]",
    "outtmpl": str(OUT / "%(title)s [%(id)s].%(ext)s"),
    "progress_hooks": [hook],
    "postprocessor_hooks": [pp],
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "no_progress": True,
    "overwrite_files": True,
    "timeout": 20,
    "retries": 1,
}

start = time.time()
with yt_dlp.YoutubeDL(opts) as ydl:
    info = ydl.extract_info(URL, download=True)
log(f"elapsed {time.time() - start:.1f}s")
log(f"requested_downloads: {json.dumps([(rd.get('filepath'), rd.get('filesize')) for rd in (info.get('requested_downloads') or [])], ensure_ascii=False)}")
log(f"events: {json.dumps(events, ensure_ascii=False)}")
log("files in out:")
for p in sorted(OUT.iterdir()):
    log(f"  {p.name} {p.stat().st_size} mtime={time.strftime('%H:%M:%S', time.localtime(p.stat().st_mtime))}")

Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\probe_run.txt").write_text("\n".join(lines), encoding="utf-8")
print("done")
