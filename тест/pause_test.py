"""Проверка паузы, возобновления и ограничения скорости на реальном видео (VK)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from core.downloader import Downloader

URL = "https://vk.com/video-114734479_456244958"
OUT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\out_pause")
LIMIT_KB = 400

logs = []
ready = []
progress = []
t0 = time.time()


def log_line(msg: str) -> None:
    logs.append(f"{time.time() - t0:5.1f}с {msg}")


def parts_count(folder: Path) -> list[str]:
    return [p.name for p in folder.iterdir() if p.name.endswith(".part") or p.name.endswith(".ytdl")]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.iterdir():
        try:
            old.unlink()
        except Exception:
            pass

    dl = Downloader(str(OUT), "bestvideo[height<=720]+bestaudio/best[height<=720]", False, "mp4", False,
                    "не нужны", "",
                    log_line,
                    lambda p, m: progress.append(m),
                    lambda p, t: ready.append((p, t)),
                    lambda state, text: log_line(text),
                    1, 0, LIMIT_KB)

    result = {"path": None, "error": None}

    def worker():
        try:
            result["path"] = dl.run(URL)
        except Exception as exc:
            result["error"] = exc

    import threading
    thread = threading.Thread(target=worker)
    thread.start()

    time.sleep(4)
    dl.pause.set()
    print("пауза запрошена через 4 с")
    time.sleep(2)
    partials = parts_count(OUT)
    print(f"недокачанные части во время паузы: {partials}")
    dl.pause.clear()
    print("возобновление")

    thread.join(timeout=300)
    if thread.is_alive():
        print("НЕ ПРОШЛО: качание не завершилось за 300 с")
        print("лог:", " | ".join(logs[-10:]))
        print("последняя готовность:", ready[-1] if ready else None)
        return 1

    ok = True
    print("ошибка:", result["error"])
    print("итог:", result["path"])
    for line in logs:
        print("  ", line)

    if result["error"]:
        ok = False
    if not result["path"]:
        ok = False
    if not any("Возобновляю" in line for line in logs):
        ok = False
        print("не найдено сообщение о возобновлении")
    if partials and not any("Продолжить не получилось" in line for line in logs):
        print("продолжение по .part сработало (часть была)")
    if parts_count(OUT):
        ok = False
        print("после завершения остались .part файлы")

    file = Path(result["path"]) if result["path"] else None
    if file and file.is_file():
        size = file.stat().st_size
        print(f"файл: {file.name} · {size / 1024 / 1024:.1f} МБ")
        if size < 1_000_000:
            ok = False
            print("файл слишком маленький")

    # Проверка ограничения скорости: 13.8 МБ при 400 КБ/с не может качаться быстрее ~30 с
    if ok and len(progress) > 1:
        fast = [m for m in progress if "МБ/с" in m and float(m.split("· ")[-1].replace(" МБ/с", "")) > 1.0]
        if fast:
            ok = False
            print(f"лимит скорости не сработал: {fast[0]}")
        else:
            print("лимит скорости соблюдается")

    # Готовность не должна падать после возобновления (значит качали дальше, а не заново)
    import re

    def to_bytes(text: str) -> int:
        match = re.search(r"Готово (\d+(?:\.\d+)?) (КБ|МБ|ГБ)", text)
        if not match:
            return -1
        value = float(match.group(1))
        unit = {"КБ": 1024, "МБ": 1024 * 1024, "ГБ": 1024 * 1024 * 1024}[match.group(2)]
        return int(value * unit)

    done = [to_bytes(t) for _, t in ready]
    done = [d for d in done if d >= 0]
    drops = [(a, b) for a, b in zip(done, done[1:]) if b < a - 1024]
    print(f"скачано байт: первая={done[0] if done else None}, последняя={done[-1] if done else None}, падений={len(drops)}")
    if drops:
        ok = False
        print("после паузы скачанное уменьшилось — качание началось заново:", drops[:3])

    print("ТЕСТ ПРОЙДЕН" if ok else "ТЕСТ НЕ ПРОЙДЕН")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
