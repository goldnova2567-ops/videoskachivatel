import subprocess, time, ctypes, sys
from pathlib import Path
from ctypes import wintypes

ROOT = Path(__file__).resolve().parent.parent
EXE = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "dist" / "Видеоскачиватель-2.3-portable.exe")
OUT = ROOT / "тест" / "shots" / (sys.argv[2] if len(sys.argv) > 2 else "exe_window.png")


def find_tk_window():
    user32 = ctypes.windll.user32
    found = []
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.HWND)

    def scan(hwnd, arg):
        if user32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            cls = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(hwnd, cls, 64)
            if cls.value == "TkTopLevel" and buf.value.strip():
                found.append((hwnd, buf.value))
        return True

    user32.EnumWindows(EnumProc(scan), 0)
    return found


def capture(hwnd, path):
    from PIL import Image
    user32 = ctypes.windll.user32
    gdi = ctypes.windll.gdi32

    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w <= 0 or h <= 0:
        print("bad rect")
        return False

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD),
            ("biWidth", wintypes.LONG),
            ("biHeight", wintypes.LONG),
            ("biPlanes", wintypes.WORD),
            ("biBitCount", wintypes.WORD),
            ("biCompression", wintypes.DWORD),
        ]

    hdc_win = user32.GetDC(hwnd)
    hdc_mem = gdi.CreateCompatibleDC(hdc_win)
    hbm = gdi.CreateCompatibleBitmap(hdc_win, w, h)
    gdi.SelectObject(hdc_mem, hbm)
    ok = user32.PrintWindow(hwnd, hdc_mem, 2)

    buf = (ctypes.c_ubyte * (w * h * 4))()
    bmi = BITMAPINFO()
    bmi.biSize = ctypes.sizeof(BITMAPINFO)
    bmi.biWidth = w
    bmi.biHeight = -h
    bmi.biPlanes = 1
    bmi.biBitCount = 32
    bmi.biCompression = 0
    lines = gdi.GetDIBits(hdc_mem, hbm, 0, h, buf, ctypes.byref(bmi), 0)

    gdi.DeleteObject(hbm)
    gdi.DeleteDC(hdc_mem)
    user32.ReleaseDC(hwnd, hdc_win)

    if not lines:
        return False

    img = Image.frombytes("RGBA", (w, h), bytes(buf))
    img.convert("RGB").save(str(path))
    print("saved", path, w, h, "printwindow_ok", ok)
    return True


proc = subprocess.Popen([EXE])
try:
    hwnd = None
    for _ in range(12):
        time.sleep(5)
        wins = find_tk_window()
        if wins:
            hwnd = wins[0][0]
            print("window title:", wins[0][1])
            break
    if not hwnd:
        print("no tk window found")
    else:
        capture(hwnd, OUT)
finally:
    proc.terminate()
