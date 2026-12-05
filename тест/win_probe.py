import ctypes
import json
import subprocess
import time
from pathlib import Path

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "dist" / "Видеоскачиватель.exe"
OUT = ROOT / "скриншоты"
CFG = ROOT / "data" / "config.json"
cfg = json.loads(CFG.read_text(encoding="utf-8"))
cfg["install_asked"] = False
CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
u = ctypes.windll.user32


class RECT(ctypes.Structure):
    _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]


CB = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def dump():
    def cb(hwnd, data):
        if u.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(hwnd, buf, 256)
            if "Видеоска" in buf.value or "Устан" in buf.value:
                r = RECT()
                u.GetWindowRect(hwnd, ctypes.byref(r))
                print(f"  {hwnd} ({r.l},{r.t},{r.r},{r.b}) {buf.value!r}")
        return True

    u.EnumWindows(CB(cb), 0)


proc = subprocess.Popen([str(EXE)])
for i in range(20):
    time.sleep(3)
    print("t=", i * 3)
    dump()

ImageGrab.grab().save(OUT / "_screen_probe.png")
proc.kill()
subprocess.run(["taskkill", "/F", "/IM", "Видеоскачиватель.exe"], capture_output=True)
