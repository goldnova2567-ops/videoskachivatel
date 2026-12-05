"""Проверка безопасного удаления: refused для чужой папки, удалено для нашей."""
import pathlib, sys, subprocess

ROOT = pathlib.Path(r"F:\AI\12-Приложения\Видеоскачиватель")
SAN = ROOT / "Песочка-Установка"
FAKE = SAN / "Чужая-Папка"
OUR = SAN / "Тест-Установка"

for folder in (FAKE, OUR):
    folder.mkdir(parents=True, exist_ok=True)

(OUR / "uninstall-info.txt").write_text("", encoding="utf-8")
(OUR / "Видеоскачиватель.exe").write_bytes(b"MZ" + b"x" * 1000)

print("=== чужая папка (без маркера)")
r = subprocess.run([sys.executable, str(ROOT / "app.py"), "--uninstall", str(FAKE)],
                   capture_output=True, text=True, timeout=60)
print(r.stdout.strip(), r.stderr.strip()[:200])
print("существовала:", FAKE.exists())

print("=== наша папка")
r = subprocess.run([sys.executable, str(ROOT / "app.py"), "--uninstall", str(OUR)],
                   capture_output=True, text=True, timeout=60)
print(r.stdout.strip(), r.stderr.strip()[:200])
print("существовала после:", OUR.exists())
