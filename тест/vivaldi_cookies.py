"""Проверка: yt-dlp умеет читать cookies Vivaldi на этом хосте."""
import os
import yt_dlp

target = os.environ.get("TARGET", "https://www.youtube.com/watch?v=jNQXAC9IVRw")

try:
    with yt_dlp.YoutubeDL({
        "skip_download": True,
        "quiet": True,
        "no_warnings": True,
        "cookiesfrombrowser": ("vivaldi", "Default", "BASICTEXT"),
        "timeout": 20,
    }) as ydl:
        info = ydl.extract_info(target, download=False)
        jar = ydl._cookiejar
        total = 0
        for domain in jar:
            for cookie in jar[domain]:
                total += 1
        print("cookies получено:", total)
        print("title:", info.get("title"))
except Exception as exc:
    print("ОШИБКА:", type(exc).__name__, str(exc)[:400])
