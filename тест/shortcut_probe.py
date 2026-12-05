"""тест/shortcut_probe.py — проверка двух способов создания ярлыка без прав администратора."""

import pathlib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

app = pathlib.Path(r"F:\AI\12-Приложения\Видеоскачиватель")
target = app / "dist" / "Видеоскачиватель.exe"

# способ 1: VBS через cscript (файл в,cp1251 — так его понимает Windows Script Host)
vbs = app / "тест" / "shortcut_probe.vbs"
text = (
    'Set shell = CreateObject("WScript.Shell")\n'
    f'lnk = shell.CreateShortcut("{app / "тест" / "Ярлык-VBS.lnk"}")\n'
    f'lnk.TargetPath = "{target}"\n'
    f'lnk.WorkingDirectory = "{app}"\n'
    "lnk.Save\n"
    'WScript.Echo "vbs ok"\n'
)
vbs.write_bytes(text.encode("cp1251"))
try:
    r = subprocess.run(["cscript", "//nologo", str(vbs)], capture_output=True, text=True, timeout=20)
    print("VBS:", r.returncode, r.stdout.strip(), r.stderr.strip())
except Exception as exc:
    print("VBS ошибка:", exc)

# способ 2: PowerShell New-Item -ItemType Shortcut
cmd = (
    "New-Item -ItemType Shortcut -Path "
    f"'{app}\\тест\\Ярлык-PS.lnk' -Target '{target}' -WorkingDirectory '{app}'"
)
try:
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=20)
    print("PS:", r.returncode, r.stdout.strip()[:200], r.stderr.strip()[:200])
except Exception as exc:
    print("PS ошибка:", exc)

for name in ("Ярлык-VBS.lnk", "Ярлык-PS.lnk"):
    p = app / "тест" / name
    print(name, "существует:", p.is_file(), p.stat().st_size if p.is_file() else 0)
