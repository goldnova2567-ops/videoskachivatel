import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"F:\AI\12-Приложения\Видеоскачиватель")

from core.installer import (
    EXE_NAME,
    create_shortcut,
    desktop_dir,
    normalize_install_path,
    write_install_info,
)

print("корни дисков:")
for p in ["D:", "D:\\", "C:", "X:", "F:", "E:\\", ""]:
    print(f"  {p!r} -> {normalize_install_path(p)}")

test_dir = Path(r"F:\AI\12-Приложения\Тест-Установка")
exe_src = Path(r"F:\AI\Архив\2.1-2026-12-05\exe\Видеоскачиватель.exe")
if exe_src.is_file():
    shutil.copy2(exe_src, test_dir / EXE_NAME)
    print("exe скопирован:", (test_dir / EXE_NAME).stat().st_size)

shortcuts = []
local = test_dir / "Ярлык Видеоскачиватель.lnk"
if create_shortcut(test_dir / EXE_NAME, local, test_dir):
    shortcuts.append(local)
    print("локальный ярлык OK", local.stat().st_size)
desk = desktop_dir()
if desk:
    dl = desk / "Видеоскачиватель.lnk"
    if create_shortcut(test_dir / EXE_NAME, dl, test_dir):
        shortcuts.append(dl)
        print("ярлык на рабочем столе OK", dl.stat().st_size)
write_install_info(test_dir, shortcuts)
print("uninstall-info.txt:", (test_dir / "uninstall-info.txt").read_text(encoding="utf-8"))
