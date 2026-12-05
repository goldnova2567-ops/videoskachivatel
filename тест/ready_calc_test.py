"""Проверка трекера готовности без сети: эмулируем hooks yt-dlp.

1) одиночное видео (видео + отдельный звук) — готовность по байтам;
2) плейлист из 3 видео — готовность по видео и байтам.
"""
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import Downloader, human_size


def make_dl(expected_bytes, total_items, fmt="best"):
    ready, file_lines, merge_lines = [], [], []
    dl = Downloader(str(Path(__file__).resolve().parent / "out_sim"), fmt, False, "mp4",
                   total_items > 1, "не нужны", "", lambda m: None,
                   lambda p, m: file_lines.append((round(p, 1), m)),
                   lambda p, t: ready.append((round(p, 1), t)),
                   lambda s, t: merge_lines.append(t),
                   total_items, expected_bytes)
    return dl, ready, file_lines, merge_lines


def video_hook(status, name, done, total, vcodec, acodec):
    return {"status": status, "filename": name, "downloaded_bytes": done,
            "total_file_size": total, "speed": 1_000_000,
            "info_dict": {"vcodec": vcodec, "acodec": acodec, "format_id": "137"}}


print("=== 1. Одно видео: 10 МБ видео + 4 МБ звук ===")
dl, ready, file_lines, merge_lines = make_dl(14_000_000, 1, "137+bestaudio/best")
dl._hook(video_hook("downloading", "a.mp4.f137.mp4", 2_000_000, 10_000_000, "avc1", "none"))
dl._hook(video_hook("downloading", "a.mp4.f140.mp4", 1_000_000, 4_000_000, "none", "mp4a"))
dl._hook(video_hook("finished", "a.mp4.f137.mp4", 10_000_000, 10_000_000, "avc1", "none"))
dl._hook(video_hook("downloading", "a.mp4.f140.mp4", 4_000_000, 4_000_000, "none", "mp4a"))
dl._hook(video_hook("finished", "a.mp4.f140.mp4", 4_000_000, 4_000_000, "none", "mp4a"))
dl._postprocessor_hook({"postprocessor": "Merger", "status": "started"})
dl._postprocessor_hook({"postprocessor": "Merger", "status": "finished"})

for item in ready:
    print(item)
expected = [
    (14.3, "Готово 1.9 МБ из 13.4 МБ"),
    (21.4, "Готово 2.9 МБ из 13.4 МБ"),
    (78.6, "Готово 10.5 МБ из 13.4 МБ"),
    (99.0, "Готово 13.4 МБ из 13.4 МБ · собираю файл"),
    (99.0, "Готово 13.4 МБ из 13.4 МБ · собираю файл"),
    (100.0, "Готово 13.4 МБ из 13.4 МБ"),
]
assert ready == expected, f"не совпало: {ready}"
assert merge_lines[0].startswith("Склеиваю") and merge_lines[1].startswith("Файл собран")
print("OK: готовность растёт по байтам, 100 % только после склейки")

print("\n=== 2. Плейлист: 3 видео ===")
dl, ready, _, _ = make_dl(0, 3)
for idx in range(3):
    name = f"v{idx}.mp4.f137.mp4"
    dl._hook(video_hook("downloading", name, 0, 2_000_000, "avc1", "none"))
    dl._hook(video_hook("downloading", name, 2_000_000, 2_000_000, "avc1", "none"))
    dl._hook(video_hook("finished", name, 2_000_000, 2_000_000, "avc1", "none"))
for item in ready:
    print(item)
assert ready[-1][0] == 100.0
assert all(p <= next_p for (p, _), (next_p, _) in zip(ready, ready[1:])), "готовность не должна падать"
print("OK: для плейлиста готовность считается по видео и не падает")

print("\n=== 3. Если размер неизвестен заранее ===")
dl, ready, _, _ = make_dl(0, 1)
dl._hook(video_hook("downloading", "x.mp4.f137.mp4", 1_000_000, 0, "avc1", "none"))
print(ready)
assert ready[-1] == (0.0, "Скачиваю: 977 КБ")
print("OK: без известных размеров показывает скачанное")
print("\nВсе проверки трекера пройдены")
