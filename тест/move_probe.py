import ctypes
import subprocess
import time
from pathlib import Path

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "dist" / "Видеоскачиватель.exe"
OUT = ROOT / "скриншоты"
u = ctypes.windll.user32


class RECT(ctypes.Structure):
    _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]


CB = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def find(title):
    res = []

    def cb(hwnd, data):
        if u.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(hwnd, buf, 256)
            if buf.value == title:
                r = RECT()
                u.GetWindowRect(hwnd, ctypes.byref(r))
                res.append((hwnd, (r.l, r.t, r.r, r.b)))
        return True

    u.EnumWindows(CB(cb), 0)
    return res


proc = subprocess.Popen([str(EXE)])
time.sleep(12)
wins = find("Видеоскачиватель")
print("before:", wins)
for h, r in wins:
    w, hh = r[2] - r[0], r[3] - r[1]
    u.MoveWindow(h, 1450, 60, max(w, 1010), max(hh, 1100), True)
time.sleep(3)
print("after:", find("Видеоскачиватель"))
for h, r in find("Видеоскачиватель"):
    ImageGrab.grab(bbox=r).save(OUT / "_exe_moved.png")
proc.kill()
subprocess.run(["taskkill", "/F", "/IM", "Видеоскачиватель.exe"], capture_output=True)
