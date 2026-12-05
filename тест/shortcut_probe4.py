"""тест/shortcut_probe4.py — сравнение: ASCII-путь против кириллического."""

import base64
import pathlib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

tmp = pathlib.Path(r"C:\Users\Dimon\AppData\Local\Temp\lnk-test")
tmp.mkdir(parents=True, exist_ok=True)

cases = {
    "ascii": (r"C:\Windows\notepad.exe", tmp / "ascii.lnk"),
    "cyrillic-dir": (r"F:\AI\12-Приложения\Видеоскачиватель\dist\Видеоскачиватель.exe", tmp / "cyr.lnk"),
}

for name, (target, lnk) in cases.items():
    script = (
        "$sh = New-Object -ComObject WScript.Shell; "
        f"$s = $sh.CreateShortcut('{lnk}'); "
        f"$s.TargetPath = '{target}'; "
        "$s.Save(); Write-Output 'ok'"
    )
    enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    r = subprocess.run(["powershell", "-NoProfile", "-EncodedCommand", enc],
                       capture_output=True, text=True, timeout=25)
    print(name, "код", r.returncode, "файл", lnk.is_file(), lnk.stat().st_size if lnk.is_file() else 0)
    if lnk.is_file():
        b = lnk.read_bytes()
        # строки в .lnk: ASCII-блоки и UTF-16LE-блоки
        print("  размер:", len(b))
        for i in range(0, min(len(b), 400), 2):
            pass
        # извлечь читаемую часть
        txt = "".join(chr(x) for x in b if 32 <= x < 127)
        print("  ascii-часть:", txt[:200])
