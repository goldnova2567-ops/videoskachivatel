"""Проверка раздела «Установка»: обзор, установка в песочку, безопасное удаление."""
import pathlib
import shutil
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from gui.app import App
from core.installer import run_uninstaller, looks_like_install_dir

SANDBOX = ROOT / "Песочка-Установка" / "Тест-Установка"
if SANDBOX.exists():
    shutil.rmtree(SANDBOX)
    print("Песочка очищена:", SANDBOX)

app = App()
app.open_settings()
app.render_section("Установка")
app.root.update()
print("Поле установки:", app.install_path_entry.get())

app.install_path_entry.delete(0, "end")
app.install_path_entry.insert(0, str(SANDBOX))
app.install_here()

deadline = time.time() + 120
while time.time() < deadline:
    app.root.update()
    app.poll_jobs()
    if looks_like_install_dir(SANDBOX):
        break
    time.sleep(0.3)

print("Установка создана:", looks_like_install_dir(SANDBOX))
print("Статус:", getattr(app, "status_text", ""))
print("Файлы:", sorted(p.name for p in SANDBOX.iterdir()))
code = run_uninstaller(str(SANDBOX))
print("Код удаления:", code)
print("Папка после удаления:", SANDBOX.exists())

from core.config import load_config, save_config
cfg = load_config()
cfg["installed"] = False
cfg["install_dir"] = ""
save_config(cfg)
print("Настройки восстановлены (портабльный режим).")
app.root.destroy()
