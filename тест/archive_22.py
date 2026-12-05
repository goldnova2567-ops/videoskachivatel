"""Архив версии 2.2 и удаление тестовой песочницы."""
import pathlib, shutil, sys

ROOT = pathlib.Path(r"F:\AI\12-Приложения\Видеоскачиватель")
ARC = ROOT / "Архив" / "2.2-2026-12-05"
CODE = ARC / "код"
EXE = ARC / "exe"
CODE.mkdir(parents=True, exist_ok=True)
EXE.mkdir(parents=True, exist_ok=True)

files = ["app.py", "requirements.txt", "README.md", "Инструкция.md", "КАРТА-КОДА.md", ".gitignore"]
for name in files:
    src = ROOT / name
    if src.is_file():
        shutil.copy2(src, CODE / name)
for folder in ("core", "gui"):
    dst = CODE / folder
    dst.mkdir(exist_ok=True)
    for f in (ROOT / folder).iterdir():
        if f.suffix == ".py":
            shutil.copy2(f, dst / f.name)

exe = ROOT / "dist" / "Видеоскачиватель.exe"
shutil.copy2(exe, EXE / "Видеоскачиватель.exe")
print("archived:", exe.stat().st_size, "байт ->", EXE)

sandbox = ROOT / "Песочка-Установка"
real = pathlib.Path(sandbox).resolve()
if str(real).startswith(str(ROOT)) and real.name == "Песочка-Установка":
    print("удаление:", real)
    shutil.rmtree(real)
    print("удалено:", not real.exists())
print("итого файлов в архиве:", sum(1 for _ in ARC.rglob("*") if _.is_file()))
