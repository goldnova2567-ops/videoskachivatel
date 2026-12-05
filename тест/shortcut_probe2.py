"""тест/shortcut_probe2.py — ярлык через PowerShell + COM (WScript.Shell)."""

import pathlib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

app = pathlib.Path(r"F:\AI\12-Приложения\Видеоскачиватель")
target = app / "dist" / "Видеоскачиватель.exe"
lnk = app / "тест" / "Ярлык-PS.lnk"

cmd = (
    "$sh = New-Object -ComObject WScript.Shell; "
    f"$s = $sh.CreateShortcut('{lnk}'); "
    f"$s.TargetPath = '{target}'; "
    f"$s.WorkingDirectory = '{app}'; "
    f"$s.Icon = '{target}'; "
    "$s.Save(); Write-Output 'ok'"
)
r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=25)
print("код:", r.returncode)
print("stdout:", r.stdout.strip())
print("stderr:", r.stderr.strip()[:300])
print("ярлык создан:", lnk.is_file(), lnk.stat().st_size if lnk.is_file() else 0)
