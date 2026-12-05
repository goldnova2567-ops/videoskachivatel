"""Снимок окна Tk/customtkinter: обходим перекрытие окна, рисуя каждое дочернее окно."""
import ctypes
from ctypes import wintypes
from pathlib import Path

from PIL import Image

user32 = ctypes.windll.user32
gdi = ctypes.windll.gdi32

ENUM_PROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.HWND)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


def render_window(hwnd, width, height, path) -> bool:
    canvas = Image.new("RGB", (width, height), (0, 0, 0))

    origin = [0, 0]

    def paint(handle):
        rect = wintypes.RECT()
        if not user32.GetWindowRect(handle, ctypes.byref(rect)):
            return
        left, top, right, bottom = rect.left, rect.top, rect.right, rect.bottom
        w = max(0, right - left)
        h = max(0, bottom - top)
        if w <= 0 or h <= 0:
            return

        dc_win = user32.GetDC(handle)
        dc_mem = gdi.CreateCompatibleDC(dc_win)
        bitmap = gdi.CreateCompatibleBitmap(dc_win, w, h)
        gdi.SelectObject(dc_mem, bitmap)
        drawn = user32.PrintWindow(handle, dc_mem, 2)

        header = BITMAPINFOHEADER()
        header.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        header.biWidth = w
        header.biHeight = -h
        header.biPlanes = 1
        header.biBitCount = 32

        buffer = (ctypes.c_char * (w * h * 4))()
        rows = gdi.GetDIBits(dc_win, bitmap, 0, h, buffer, ctypes.byref(header), 0)

        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(dc_mem)
        user32.ReleaseDC(handle, dc_win)

        if drawn and rows:
            piece = Image.frombytes("RGB", (w, h), bytes(buffer), "raw", "BGRX")
            canvas.paste(piece, (left - origin[0], top - origin[1]))

    parent = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(parent))
    origin[0] = parent.left
    origin[1] = parent.top

    paint(hwnd)
    children = []

    def collect(child, _arg):
        children.append(child)
        return True

    user32.EnumChildWindows(hwnd, ENUM_PROC(collect), 0)
    for child in children:
        paint(child)

    canvas.save(path)
    return True


if __name__ == "__main__":
    import sys
    import time

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from app import App

    url = sys.argv[1] if len(sys.argv) > 1 else "https://vk.com/video-114734479_456244958"

    app = App()
    app.root.update()
    app.url_var.set(url)
    app.check()
    deadline = time.time() + 40
    while app.preview is None and time.time() < deadline:
        app.root.update()
        time.sleep(0.15)

    app.root.update_idletasks()
    out = r"F:\AI\12-Приложения\Видеоскачиватель\тест\gui_window.png"
    ok = render_window(app.root.winfo_id(), app.root.winfo_width(), app.root.winfo_height(), out)
    print("captured" if ok else "capture failed")
    app.root.destroy()
