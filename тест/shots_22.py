"""Скриншоты интерфейса Видеоскачивателя 2.2 для GitHub.

Запускает реальный exe (окно установки + главное окно), затем снимает
настройки и очередь из GUI-кода (тот же интерфейс 2.2).
"""
from __future__ import annotations

import ctypes
import json
import subprocess
import sys
import time
from pathlib import Path

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "скриншоты"
OUT.mkdir(exist_ok=True)
EXE = ROOT / "dist" / "Видеоскачиватель.exe"
CFG = ROOT / "data" / "config.json"

u = ctypes.windll.user32


class RECT(ctypes.Structure):
    _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]


CB = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def find(title: str):
    best = None

    def cb(hwnd, data):
        nonlocal best
        if u.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(hwnd, buf, 256)
            if buf.value == title:
                r = RECT()
                u.GetWindowRect(hwnd, ctypes.byref(r))
                area = (r.r - r.l) * (r.b - r.t)
                if best is None or area > best[2]:
                    best = (hwnd, (r.l, r.t, r.r, r.b), area)
        return True

    u.EnumWindows(CB(cb), 0)
    return best


def pump(root, seconds=1.2):
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.05)


def shot(name, found):
    if not found:
        print("MISS", name)
        return
    img = ImageGrab.grab(bbox=found[1])
    path = OUT / name
    img.save(path)
    print(name, img.size, path.stat().st_size)


def kill_exe():
    subprocess.run(["taskkill", "/F", "/IM", "Видеоскачиватель.exe"], capture_output=True)
    time.sleep(2)


def exe_part():
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    cfg["install_asked"] = False
    cfg["queue_enabled"] = False
    CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    proc = subprocess.Popen([str(EXE)])
    time.sleep(12)

    inst = find("Установка Видеоскачивателя")
    if inst:
        u.MoveWindow(inst[0], 1500, 700, 640, 560, True)
        time.sleep(2)
        shot("exe_install_2.2.png", find("Установка Видеоскачивателя"))

    main = find("Видеоскачиватель")
    if main:
        u.MoveWindow(main[0], 1450, 60, 1010, 1100, True)
        time.sleep(2)
        shot("exe_main_2.2.png", find("Видеоскачиватель"))

    proc.kill()
    kill_exe()
    print("exe closed")


def app_part():
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    cfg["queue_enabled"] = True
    CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    from gui.app import App

    app = App()
    pump(app.root, 2.0)
    u.MoveWindow(find("Видеоскачиватель")[0], 1450, 60, 1010, 1100, True)
    pump(app.root, 1.0)

    app.open_settings()
    pump(app.root, 1.5)
    app.set_section("История")
    pump(app.root, 1.5)
    s = find("Настройки")
    if s:
        u.MoveWindow(s[0], 1450, 200, 660, 620, True)
        time.sleep(1.5)
        shot("exe_settings_2.2.png", find("Настройки"))

    app.show_queue_view()
    for title, status, label, pct in (
        ("Как выбрать качество видео", "готово", "1080p · 240 МБ", 100.0),
        ("Обзор нейросетей 2026", "качается", "720p · 180 МБ", 64.0),
        ("Подборка треков VK Music", "ожидает", "1080p · 310 МБ", 0.0),
    ):
        app.queue.append({
            "url": "https://vk.com/video-114734479_456244958", "id": "",
            "title": title, "label": label, "fmt": "max", "bytes": 240_000_000,
            "height": 1080, "duration": 300, "status": status,
            "status_text": status, "percent": pct,
            "done": int(pct * 2_400_000), "total": 240_000_000,
            "path": "", "thumb": None, "thumb_image": None, "widgets": None,
            "audio": False, "playlist": False,
        })
    app.render_queue()
    pump(app.root, 1.5)
    shot("exe_queue_2.2.png", find("Видеоскачиватель"))

    app.root.destroy()
    cfg["queue_enabled"] = False
    CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print("done")


if __name__ == "__main__":
    kill_exe()
    exe_part()
    app_part()
