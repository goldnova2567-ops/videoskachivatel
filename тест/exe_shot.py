"""Запускает exe и перечисляет все окна с заголовком «Видеоскачиватель»."""
import ctypes
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from window_shot import render_window

user32 = ctypes.windll.user32
EXE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    r"F:\AI\12-Приложения\Видеоскачиватель\dist\Видеоскачиватель.exe")
OUT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест")
name = sys.argv[2] if len(sys.argv) > 2 else "хайп"

EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.HWND)

found = []

def scan(hwnd, arg):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    title = buf.value
    if title and "Видеоскачиватель" in title:
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        found.append((hwnd, title, rect.right - rect.left, rect.bottom - rect.top))
    return True

proc = subprocess.Popen([str(EXE)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

for _ in range(120):
    found.clear()
    user32.EnumWindows(EnumProc(scan), 0)
    if found:
        break
    time.sleep(0.5)

time.sleep(5)
found.clear()
user32.EnumWindows(EnumProc(scan), 0)

for hwnd, title, w, h in found:
    print(f"hwnd={hwnd} title={title!r} size={w}x{h}")
    render_window(hwnd, w, h, str(OUT / f"exe_{name}_{hwnd}.png"))

proc.terminate()
print("окон:", len(found))
