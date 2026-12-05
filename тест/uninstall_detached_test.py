"""Проверка: detached Uninstall.bat реально удаляет папку (песочница)."""
import os, subprocess, time, pathlib

SAN = pathlib.Path(r"F:\AI\12-Приложения\Видеоскачиватель\Песочка-Установка")
TARGET = SAN / "Тест-Установка"
TARGET.mkdir(parents=True, exist_ok=True)
for name in ("Видеоскачиватель.exe", "Uninstall.bat", "uninstall-info.txt"):
    p = TARGET / name
    if name.endswith(".bat"):
        p.write_bytes((SAN / "Uninstall.bat").read_bytes()) if (SAN / "Uninstall.bat").exists() else None
    else:
        p.write_bytes(b"MZ" + b"x" * 2000)
print("target:", TARGET, "exists:", TARGET.exists())

bat = TARGET / "Uninstall.bat"
if not bat.exists():
    import core.installer as ins
    ins.write_uninstaller(TARGET)
    print("bat written by installer")

subprocess.run(["cmd", "/c", str(bat), str(TARGET), "run"], timeout=60)
time.sleep(8)
print("after run, exists:", TARGET.exists())
if TARGET.exists():
    print(list(os.listdir(TARGET)))
