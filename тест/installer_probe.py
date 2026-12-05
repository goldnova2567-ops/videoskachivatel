import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"F:\AI\12-Приложения\Видеоскачиватель")

from core.installer import (
    default_install_dir,
    display_install_path,
    normalize_install_path,
    system_requirements,
)

print("deфолт:", default_install_dir())
for p in ["D:", "C:\\", "F:\\AI", "", "C:\\Users\\Dimon", "F:\\", "D:\\Games", "X:", "F:\\AI\\12-Приложения"]:
    n = normalize_install_path(p)
    print(f"{p!r} -> {n}   (показ: {display_install_path(n)})")

print("\nТребования:")
for line in system_requirements():
    print(" ", line)
