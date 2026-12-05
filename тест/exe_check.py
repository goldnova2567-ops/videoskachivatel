import subprocess, time, ctypes, json, sys
from pathlib import Path
from ctypes import wintypes

ROOT = Path(__file__).resolve().parent.parent
EXE = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "dist" / "Видеоскачиватель-2.3-portable.exe")

proc = subprocess.Popen([EXE])
time.sleep(40)

user32 = ctypes.windll.user32
rows = []
EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.HWND)

def scan(hwnd, arg):
    if user32.IsWindowVisible(hwnd):
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        rows.append({"title": buf.value, "class": cls.value, "pid": pid.value})
    return True

user32.EnumWindows(EnumProc(scan), 0)

out = ROOT / "тест" / "windows_dump.json"
out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

try:
    from PIL import ImageGrab
    ImageGrab.grab().save(str(ROOT / "тест" / "shots" / "screen_exe.png"))
    print("screenshot saved")
except Exception as exc:
    print("grab err", exc)

print("pid", proc.pid, "alive", proc.poll() is None)
print("windows with 'Видеоскачив':", [r for r in rows if "Видеоскачив" in r["title"]])
print("tk windows:", [r for r in rows if "Tk" in r["class"]])
proc.terminate()
