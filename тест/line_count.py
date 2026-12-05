import pathlib

files = [
    "app.py",
    "core/__init__.py",
    "core/config.py",
    "core/palette.py",
    "core/utils.py",
    "core/probe.py",
    "core/downloader.py",
    "core/cli.py",
    "gui/__init__.py",
    "gui/widgets.py",
    "gui/settings_window.py",
    "gui/app.py",
    "КАРТА-КОДА.md",
]
root = pathlib.Path(__file__).resolve().parent.parent
for name in files:
    p = root / name
    if p.is_file():
        print(f"{name} = {len(p.read_text(encoding='utf-8').splitlines())} lines")
    else:
        print(f"{name} = MISSING")

arch = root / "Архив" / "1.1-2026-12-04" / "код" / "app.py"
if arch.is_file():
    print(f"archive_app = {len(arch.read_text(encoding='utf-8').splitlines())} lines")
