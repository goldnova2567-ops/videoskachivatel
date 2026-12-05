"""Реальный тест: установка 2.2 в песочницу, запуск, удалённий Uninstall.bat."""
import os, subprocess, time, pathlib, shutil

ROOT = pathlib.Path(r"F:\AI\12-Приложения\Видеоскачиватель")
SAN = ROOT / "Песочка-Установка"
TARGET = SAN / "Тест-Установка-22"

import sys
sys.path.insert(0, str(ROOT))
from core.installer import install, uninstall, display_install_path

ok, msg, path = install(str(TARGET))
print("install:", ok, msg)
print("files:", sorted(p.name for p in path.iterdir()))

exe = path / "Видеоскачиватель.exe"
print("exe exists:", exe.exists(), exe.stat().st_size)

proc = subprocess.Popen([str(exe)])
print("pid:", proc.pid)
time.sleep(6)
print("alive:", proc.poll() is None)

subprocess.Popen(["cmd", "/c", "start", "", str(path / "Uninstall.bat"), str(path), "run"])
time.sleep(20)
print("alive after uninstall:", proc.poll() is None)
print("target exists:", TARGET.exists())
if TARGET.exists():
    print("left:", sorted(p.name for p in TARGET.iterdir()))
