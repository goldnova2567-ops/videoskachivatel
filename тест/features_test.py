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

# 3. Окно настроек: все новые элементы
app.open_settings()
app.root.update()
time.sleep(0.5)
app.root.update()
for name in ("history_check", "history_limit_var", "speed_check", "speed_var",
             "repo_var", "donate_var", "update_note", "log_link"):
    if not hasattr(app, name):
        fail.append(f"в настройках нет элемента {name}")
print("темы:", list(app.settings_window.winfo_children()) and "есть")

render_window(app.settings_window.winfo_id(), app.settings_window.winfo_width(),
              app.settings_window.winfo_height(), str(SHOT / "settings_2.0.png"))
print("окно настроек:", app.settings_window.winfo_width(), app.settings_window.winfo_height())

# 4. Лимит скорости: кнопки +/- меняют значение и сохраняют в конфиг
app.speed_check.select()
app.speed_var.set("2000")
app.adjust_speed(500)
print("скорость после +:", app.speed_var.get())
if app.speed_var.get() != "2500":
    fail.append("кнопка + не изменила лимит")
app.adjust_speed(-500)
print("скорость после -:", app.speed_var.get())

# 5. Проверка обновления без репозитория (без сети)
app.repo_var.set("")
app.check_for_update()
for _ in range(40):
    app.root.update()
    time.sleep(0.1)
    if "не настроены" in app.update_note.cget("text").lower():
        break
print("проверка обновления:", app.update_note.cget("text"))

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
if fail:
    print("ПРОБЛЕМЫ:", fail)
    raise SystemExit(1)
print("ТЕСТ ПРОЙДЕН")
