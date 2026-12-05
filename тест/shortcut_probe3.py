"""тест/shortcut_probe3.py — ярлык через PowerShell с -EncodedCommand (без проблем с кодировкой)."""

import base64
import pathlib
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

app = pathlib.Path(r"F:\AI\12-Приложения\Видеоскачиватель")
target = app / "dist" / "Видеоскачиватель.exe"
lnk = app / "тест" / "Ярлык-ENC.lnk"

script = (
    "$sh = New-Object -ComObject WScript.Shell; "
    f"$s = $sh.CreateShortcut('{lnk}'); "
    f"$s.TargetPath = '{target}'; "
    f"$s.WorkingDirectory = '{app}'; "
    f"$s.Description = 'Видеоскачиватель'; "
    "$s.Save(); Write-Output 'ok'"
)
encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
r = subprocess.run(["powershell", "-NoProfile", "-EncodedCommand", encoded],
                   capture_output=True, text=True, timeout=25)
print("код:", r.returncode, "| stdout:", r.stdout.strip(), "| stderr:", r.stderr.strip()[:200])
print("ярлык:", lnk.is_file(), lnk.stat().st_size if lnk.is_file() else 0)

if lnk.is_file():
    b = lnk.read_bytes()
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00|[\xd0-\xdf]\x04){6,}", b):
        print("utf16:", m.group().decode("utf-16-le"))
