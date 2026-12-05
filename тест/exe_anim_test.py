"""Снимает окно exe дважды и сравнивает кадры: если звёзды мерцают, кадры различаются."""
import ctypes
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from window_shot import render_window

user32 = ctypes.windll.user32
EXE = Path(r"F:\AI\12-Приложения\Видеоскачиватель\dist\Видеоскачиватель.exe")
OUT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест")

proc = subprocess.Popen([str(EXE)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

hwnd = 0
for _ in range(60):
    hwnd = user32.FindWindowW(None, "Видеоскачиватель")
    if hwnd:
        break
    time.sleep(0.5)

if not hwnd:
    print("окно не найдено")
else:
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    a = OUT / "exe_anim_1.png"
    b = OUT / "exe_anim_2.png"
    render_window(hwnd, w, h, str(a))
    time.sleep(2.5)
    render_window(hwnd, w, h, str(b))
    same = a.read_bytes() == b.read_bytes()
    print(f"окно {w}x{h}, кадры одинаковые: {same} ( мерцают звёзды = разные )")

subprocess.run(["taskkill", "/F", "/IM", "Видеоскачиватель.exe"], stdout=subprocess.DEVNULL,
               stderr=subprocess.DEVNULL)
print("Processes closed")
