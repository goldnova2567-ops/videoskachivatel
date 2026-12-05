"""Диагностика: что именно отдаёт VK при selector bestvideo+bestaudio."""
import sys
import yt_dlp

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

url = "https://vk.com/video-114734479_456244958"
fmt = "bestvideo[height<=720]+bestaudio/best[height<=720]"

opts = {
    "format": fmt,
    "outtmpl": r"F:\AI\12-Приложения\Видеоскачиватель\тест\out\%(title)s [%(id)s].%(ext)s",
    "merge_output_format": "mp4",
    "quiet": True,
    "no_warnings": True,
    "no_progress": True,
    "timeout": 20,
    "retries": 1,
}

try:
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        print("ext:", info.get("ext"))
        print("filepath:", info.get("filepath"))
        print("requested:", [f.get("format_id") for f in info.get("requested_formats") or []])
except Exception as exc:
    print("ОШИБКА:", type(exc).__name__, exc)
