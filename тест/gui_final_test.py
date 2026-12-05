"""Финальная проверка GUI: вставка (Ctrl+В на русской раскладке), watchdog против зависания,
зелёный трекер готовности и индикатор склейки. Снимает окно в моменты скачивания."""
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app as app_module
from app import App, human_size
from window_shot import render_window

URL = "https://vk.com/video-114734479_456244958"
OUT = r"F:\AI\12-Приложения\Видеоскачиватель\тест\out_final"
SHOT_DIR = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\shots")
SHOT_DIR.mkdir(exist_ok=True)
report = []


def snap(name):
    app.root.update_idletasks()
    render_window(app.root.winfo_id(), app.root.winfo_width(), app.root.winfo_height(),
                  str(SHOT_DIR / name))
    report.append(
        f"{name}: готовность={app.ready_label.cget('text')} скорость={app.speed_label.cget('text')} "
        f"склейка={app.merge_label.cget('text')} статус={app.status_label.cget('text')}"
    )


def pump(seconds):
    """Держит интерфейс живым, не запуская mainloop."""
    end = time.time() + seconds
    while time.time() < end:
        app.root.update()
        time.sleep(0.1)


app = App()
app.root.update()
app.out_var.set(OUT)
app.cookies_var.set("не нужны")

# 1. Вставка из буфера: кнопка «Вставить»
app.root.clipboard_clear()
app.root.clipboard_append(URL)
app.paste_url()
assert app.url_var.get() == URL, "кнопка «Вставить» не сработала"
print("1) кнопка «Вставить»:", app.url_var.get())

# 2. Связки Ctrl+В зарегистрированы (Tk не умеет их через event_generate, проверяем реестр bindings)
inner = getattr(app.url_var, "_entry", app.url_var)
for combo in ("<Control-v>", "<Control-V>", "<Control-Cyrillic_ve>", "<Control-Cyrillic_VE>", "<KeyPress>"):
    script = inner.bind(combo)
    print(f"2) связка {combo}: {script[:60]}")
    assert script, f"связка {combo} не зарегистрирована"

# 3. Watchdog: имитируем зависшую проверку ссылки
original_probe = app_module.probe


def hanging_probe(*args, **kwargs):
    time.sleep(40)
    raise RuntimeError("симуляция зависания")


app_module.probe = hanging_probe
app.check()
pump(14)
print("3а) через 14 с статус:", app.status_label.cget("text"))
snap("60_watchdog_soft.png")
pump(20)
print("3б) через 34 с статус:", app.status_label.cget("text"))
snap("61_watchdog_strong.png")
app.cancel()
pump(1)
print("3в) после «Отменить» статус:", app.status_label.cget("text"),
      "кнопка «Скачать»:", app.download_btn.cget("state"))
app_module.probe = original_probe

# 4. Реальное скачивание с трекером готовности
app.check()
deadline = time.time() + 45
while app.preview is None and time.time() < deadline:
    app.root.update()
    time.sleep(0.2)

if not app.options:
    print("варианты не появились")
    sys.exit(1)

choice = max(app.options, key=lambda o: o.get("bytes") or 0)
app.select_option(choice)
print("4) выбран вариант:", choice["label"], "· оценка", human_size(choice.get("bytes") or 0))
snap("30_before_start.png")

app.start()
partial_seen = False
for i in range(40):
    app.root.update()
    time.sleep(0.15)
    if 0 < app.ready_value < 0.99:
        partial_seen = True
        snap(f"40_progress_{i:02d}.png")
    elif i % 4 == 0:
        snap(f"40_progress_{i:02d}.png")
    status = app.status_label.cget("text")
    if "Сохранено" in status or "не завершилось" in status:
        break

snap("50_done.png")
print("5) частичная готовность видна:", partial_seen)
print("6) итог:", app.status_label.cget("text"))
app.root.update()
time.sleep(0.5)
app.root.destroy()

Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\gui_final_report.txt").write_text("\n".join(report), encoding="utf-8")
print("готово")
