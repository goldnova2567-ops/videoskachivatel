"""Проверка новых элементов интерфейса: настройки, журнал, пауза, один индикатор."""
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app as app_module
from app import App
from core.downloader import Downloader
from core.history import add_record, load_history
from gui.history_window import show_history_window
from window_shot import render_window

SHOT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\shots")
SHOT.mkdir(exist_ok=True)

opened = []


def fake_startfile(path):
    opened.append(str(path))


app_module.os.startfile = fake_startfile

from app import DATA_DIR

history_backup = None
if (DATA_DIR / "history.json").exists():
    history_backup = (DATA_DIR / "history.json").read_bytes()
config_backup = None
if (DATA_DIR / "config.json").exists():
    config_backup = (DATA_DIR / "config.json").read_bytes()

fail = []

app = App()
app.root.update()

# 1. Один индикатор готовности: зелёная полоса + текстовая строка, синей полосы нет
if not hasattr(app, "ready_bar") or not hasattr(app, "speed_label"):
    fail.append("нет трекера готовности (ready_bar/speed_label)")
if hasattr(app, "progress"):
    fail.append("осталась вторая полоса прогресса (app.progress)")

# 2. Кнопка паузы
if not hasattr(app, "pause_btn"):
    fail.append("нет кнопки «Пауза»")
else:
    print("кнопка паузы:", app.pause_btn.cget("text"))
    fake = Downloader(str(Path("тест/out_fake")), "best", False, "mp4", False, "не нужны", "",
                      lambda m: None, lambda p, m: None)
    app.downloader = fake
    app.toggle_pause()
    print("после нажатия:", app.pause_btn.cget("text"))
    if app.pause_btn.cget("text") != "Возобновить":
        fail.append("пауза не переключила кнопку")
    app.toggle_pause()
    print("снова:", app.pause_btn.cget("text"), "pause.is_set =", fake.pause.is_set())
    app.downloader = None

# 3. Окно настроек: каждый раздел рисуется отдельно и содержит свои элементы
app.open_settings()
app.root.update()
time.sleep(0.5)
app.root.update()
need = {
    "Внешний вид": ("scale_label",),
    "История": ("history_check", "history_limit_var"),
    "Очередь": ("queue_check",),
    "Показ работы": ("logs_check",),
    "Трафик": ("speed_check", "speed_var"),
    "Обновление": ("update_note",),
    "Установка": ("install_path_entry",),
    "О программе": ("donate_var",),
}
for section, names in need.items():
    app.set_section(section)
    app.root.update()
    time.sleep(0.3)
    app.root.update()
    for name in names:
        if not hasattr(app, name):
            fail.append(f"в разделе «{section}» нет элемента {name}")
    render_window(app.settings_window.winfo_id(), app.settings_window.winfo_width(),
                  app.settings_window.winfo_height(), str(SHOT / f"settings_{section}.png"))
    print(f"раздел «{section}»:", app.settings_window.winfo_width(), "x", app.settings_window.winfo_height())
if hasattr(app, "repo_var"):
    fail.append("в разделе «Обновление» осталось поле репозитория (repo_var)")

# 4. Лимит скорости: кнопки +/- меняют значение и сохраняют в конфиг
app.set_section("Трафик")
app.root.update()
time.sleep(0.3)
app.speed_check.select()
app.speed_var.set("2000")
app.adjust_speed(500)
print("скорость после +:", app.speed_var.get())
if app.speed_var.get() != "2500":
    fail.append("кнопка + не изменила лимит")
app.adjust_speed(-500)
print("скорость после -:", app.speed_var.get())

# 5. Проверка обновления: репозиторий вшит, поле в настройках не нужно
app.set_section("Обновление")
app.root.update()
time.sleep(0.3)
app.check_for_update()
for _ in range(60):
    app.root.update()
    time.sleep(0.1)
    note = app.update_note.cget("text")
    if "Проверяю" not in note:
        break
print("проверка обновления:", app.update_note.cget("text"))
if "Проверяю" in app.update_note.cget("text"):
    fail.append("проверка обновления не завершилась сообщением")

# 6. «О программе» и «Донат»
app.show_about()
app.root.update()
time.sleep(0.4)
app.root.update()
about = [w for w in app.root.winfo_children() if isinstance(w, app_module.ctk.CTkToplevel)
         and w.title() == "О программе"]
if about:
    render_window(about[0].winfo_id(), about[0].winfo_width(), about[0].winfo_height(),
                  str(SHOT / "about.png"))
if not hasattr(app, "github_link"):
    fail.append("в «О программе» нет ссылки на GitHub")
else:
    print("ссылка в «О программе»:", app.github_link.cget("text"))
app.show_donate()
app.root.update()
time.sleep(0.4)
app.root.update()

# 7. Журнал скачиваний
add_record("Неверные | Трейлер", "https://vk.com/video-114734479_456244958", "видео",
           r"F:\AI\12-Приложения\Видеоскачиватель\Скачанное\test.mp4", 13_700_000)
add_record("Звуковая дорожка", "https://vk.com/video-114734479_456244958", "звук",
           r"F:\AI\12-Приложения\Видеоскачиватель\Скачанное\test.mp3", 2_000_000)
hist = show_history_window(app)
app.root.update()
time.sleep(0.6)
app.root.update()
render_window(hist.winfo_id(), hist.winfo_width(), hist.winfo_height(), str(SHOT / "history_2.0.png"))
print("журнал открыт, записей:", len(load_history()))

# 8. Главное окно со всеми темами
for theme in ("Светлая", "Тёмная", "Космос", "Барби"):
    app.theme = theme
    app.rebuild_ui()
    app.root.update()
    render_window(app.root.winfo_id(), app.root.winfo_width(), app.root.winfo_height(),
                  str(SHOT / f"main_{theme}.png"))
    print("тема", theme, "окно", app.root.winfo_width(), "x", app.root.winfo_height())

app.root.destroy()
print("открыто startfile:", opened)
if history_backup is not None:
    (DATA_DIR / "history.json").write_bytes(history_backup)
else:
    try:
        (DATA_DIR / "history.json").unlink()
    except Exception:
        pass
if config_backup is not None:
    (DATA_DIR / "config.json").write_bytes(config_backup)
if fail:
    print("ПРОБЛЕМЫ:", fail)
    raise SystemExit(1)
print("ТЕСТ ПРОЙДЕН")
