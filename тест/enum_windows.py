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


def cb(hwnd, data):
    if u.IsWindowVisible(hwnd):
        buf = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(hwnd, buf, 256)
        if buf.value:
            r = RECT()
            u.GetWindowRect(hwnd, ctypes.byref(r))
            print(f"{hwnd} ({r.l},{r.t},{r.r},{r.b}) {buf.value!r}")
    return True


proc = subprocess.Popen([str(EXE)])
time.sleep(9)
u.EnumWindows(CB(cb), 0)
ImageGrab.grab().save(OUT / "_screen_probe.png")
proc.kill()
