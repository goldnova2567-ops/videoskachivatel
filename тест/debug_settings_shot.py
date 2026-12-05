"""Сколько дочерних окон у окна настроек и что они рисуют."""
import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import App
from window_shot import render_window

user32 = ctypes.windll.user32
ENUM_PROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.HWND)

app = App()
app.root.update()
app.open_settings()
for _ in range(30):
    app.root.update()
time.sleep(0.6)

win = app.settings_window
hwnd = win.winfo_id()
print("hwnd:", hwnd, "size:", win.winfo_width(), win.winfo_height())

children = []

def collect(child, arg):
    rect = wintypes.RECT()
    user32.GetWindowRect(child, ctypes.byref(rect))
    children.append((child, rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top))
    return True

user32.EnumChildWindows(hwnd, ENUM_PROC(collect), 0)
print("children:", len(children))
for item in children[:12]:
    print(item)

render_window(hwnd, win.winfo_width(), win.winfo_height(),
              str(Path(__file__).resolve().parent / "settings_debug.png"))
app.root.destroy()
