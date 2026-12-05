"""Реальная проверка: одно видео в 720p и 1080p — два разных файла, а не перезапись."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.downloader import Downloader
from core.config import find_ffmpeg
from core.probe import probe, quality_options

URL = "https://vk.com/video-114734479_456244958"
OUT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\out_real_res")
OUT.mkdir(parents=True, exist_ok=True)

info = probe(URL, "не нужны", "", False)
opts = quality_options(info, find_ffmpeg())
print("id =", info.get("id"))
for o in opts[:4]:
    print("  вариант:", o["label"], "fmt:", o["fmt"], "height:", o.get("height"))

chosen = {}
for want in (720, 1080):
    for o in opts:
        if o.get("height") == want:
            chosen[want] = o
            break
    if want not in chosen:
        print(f"!! {want}p не найден у этого видео")

results = []
for want, o in chosen.items():
    d = Downloader(
        str(OUT),
        o["fmt"],
        False,
        "mp4",
        False,
        "не нужны",
        "",
        lambda m: print("   log:", m),
        lambda p, t: None,
        lambda p, t: None,
        lambda s, t: None,
        total_items=1,
        expected_bytes=int(o.get("bytes") or 0),
        quality_tag=f"{want}p",
        video_id=str(info.get("id") or ""),
    )
    start = time.time()
    d.run(URL)
    results.append((want, time.time() - start))
    print(f"готово {want}p за {results[-1][1]:.1f} с")

files = sorted(OUT.glob("*"))
print("\nфайлы в папке:")
for f in files:
    print(f"  {f.name}  {f.stat().st_size} Б")

names = [f.name for f in files]
tags = {n for n in names if "720p" in n} | {n for n in names if "1080p" in n}
assert len(names) == len(chosen), f"ожидалось {len(chosen)} файла, получили {len(names)}"
assert all("p." in n for n in names), "все файлы должны иметь пометку разрешения"
print("\nИТОГ: разные разрешения — разные файлы")
