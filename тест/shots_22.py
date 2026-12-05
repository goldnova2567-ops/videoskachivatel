"""Скриншоты интерфейса 2.2: главное окно — из exe, остальные — из GUI-кода."""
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
EXE = ROOT / "dist" / "Видеоскачиватель.exe"
CFG = ROOT / "data" / "config.json"
u = ctypes.windll.user32


class RECT(ctypes.Structure):
    _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]


def rect_of(hwnd):
    target = u.GetParent(hwnd) or hwnd
    r = RECT()
    u.GetWindowRect(target, ctypes.byref(r))
    return (r.l, r.t, r.r, r.b)


def pump(root, sec=1.0):
    end = time.time() + sec
    while time.time() < end:
        root.update()
        time.sleep(0.03)


def place(win, x, y):
    win.geometry(f"{win.winfo_reqwidth()}x{win.winfo_reqheight()}+{x}+{y}")


def save(name, win):
    box = rect_of(win.winfo_id())
    img = ImageGrab.grab(bbox=box)
    p = OUT / name
    img.save(p)
    print(name, img.size, p.stat().st_size)


def main():
    subprocess.run(["taskkill", "/F", "/IM", "Видеоскачиватель.exe"], capture_output=True)
    time.sleep(2)
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    cfg["install_asked"] = True
    cfg["queue_enabled"] = False
    CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    proc = subprocess.Popen([str(EXE)])
    time.sleep(12)
    best = None
    CB = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, data):
        nonlocal best
        if u.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(hwnd, buf, 256)
            if buf.value == "Видеоскачиватель":
                r = RECT()
                u.GetWindowRect(hwnd, ctypes.byref(r))
                area = (r.r - r.l) * (r.b - r.t)
                if best is None or area > best[2]:
                    best = (hwnd, (r.l, r.t, r.r, r.b), area)
        return True

    u.EnumWindows(CB(cb), 0)
    if best:
        w, h = best[1][2] - best[1][0], best[1][3] - best[1][1]
        u.MoveWindow(best[0], 1450, 60, w, h, True)
        time.sleep(2)
        r = RECT()
        u.GetWindowRect(best[0], ctypes.byref(r))
        img = ImageGrab.grab(bbox=(r.l, r.t, r.r, r.b))
        img.save(OUT / "exe_main_2.2.png")
        print("exe_main_2.2.png", img.size, (OUT / "exe_main_2.2.png").stat().st_size)
    proc.kill()
    subprocess.run(["taskkill", "/F", "/IM", "Видеоскачиватель.exe"], capture_output=True)
    time.sleep(2)

    import gui.install_dialog as idlg

    made = []
    orig = idlg.make_dialog

    def traced(app, *a, **k):
        w = orig(app, *a, **k)
        made.append(w)
        return w

    idlg.make_dialog = traced
    cfg["install_asked"] = False
    cfg["queue_enabled"] = True
    CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    from gui.app import App

    app = App()
    pump(app.root, 2.0)

    if made:
        dlg = made[-1]
        pump(app.root, 1.0)
        place(dlg, 1550, 700)
        pump(app.root, 1.0)
        save("exe_install_2.2.png", dlg)
        dlg.destroy()
        pump(app.root, 0.5)

    app.root.geometry("994x1060+1450+60")
    pump(app.root, 1.0)

    app.open_settings()
    pump(app.root, 1.2)
    app.settings_section = "История"
    app.render_settings()
    pump(app.root, 1.2)
    app.settings_window.geometry(
        f"{app.settings_window.winfo_reqwidth()}x{app.settings_window.winfo_reqheight()}+1550+200"
    )
    pump(app.root, 1.0)
    save("exe_settings_2.2.png", app.settings_window)
    app.settings_window.destroy()
    pump(app.root, 0.5)

    app.show_queue_view()
    for title, status, label, pct in (
        ("Как выбрать качество видео", "готово", "1080p · 240 МБ", 100.0),
        ("Обзор нейросетей 2026", "качается", "720p · 180 МБ", 64.0),
        ("Подборка треков VK Music", "ожидает", "1080p · 310 МБ", 0.0),
    ):
        app.queue.append({
            "url": "https://vk.com/video-114734479_456244958", "id": "",
            "title": title, "label": label, "fmt": "max", "bytes": 240_000_000,
            "height": 1080, "duration": 300, "status": status, "status_text": status,
            "percent": pct, "done": int(pct * 2_400_000), "total": 240_000_000,
            "path": "", "thumb": None, "thumb_image": None, "widgets": None,
            "audio": False, "playlist": False,
        })
    app.render_queue()
    app.root.geometry("994x1060+1450+60")
    pump(app.root, 1.5)
    save("exe_queue_2.2.png", app.root)

    app.root.destroy()
    cfg["install_asked"] = True
    cfg["queue_enabled"] = False
    CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print("done")


if __name__ == "__main__":
    main()
