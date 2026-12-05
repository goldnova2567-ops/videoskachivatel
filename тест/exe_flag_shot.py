"""Снимок окна собранного exe: ищем окно через FindWindowW (EnumWindows в песочнице не работает).

Запуск: pwsh Start-Process exe отдельно, потом python тест\exe_flag_shot.py <имя-файла>
"""
import ctypes
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from window_shot import render_window

user32 = ctypes.windll.user32
OUT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\shots")
name = sys.argv[1] if len(sys.argv) > 1 else "exe"

hwnd = user32.FindWindowW(None, "Видеоскачиватель")
if not hwnd:
    print("окно не найдено")
    sys.exit(1)

from ctypes import wintypes

rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
w, h = rect.right - rect.left, rect.bottom - rect.top
print(f"hwnd={hwnd} size={w}x{h}")
render_window(hwnd, w, h, str(OUT / f"{name}.png"))
print("снимок сохранён")
