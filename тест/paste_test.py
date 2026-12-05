"""Проверяет логику вставки Ctrl+В при русской раскладке (Tk не принимает
синтетические события клавиш на этом хосте, поэтому тестируем обработчик напрямую)."""
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import App


class FakeEvent:
    def __init__(self, keysym, keycode, state):
        self.keysym = keysym
        self.keycode = keycode
        self.state = state


app = App()
app.root.update()
app.root.clipboard_clear()
app.root.clipboard_append("https://vk.com/video-114734479_456244958")

inner = getattr(app.url_var, "_entry", app.url_var)
for combo in ("<Control-v>", "<Control-V>", "<Control-Cyrillic_ve>", "<Control-Cyrillic_VE>", "<KeyPress>"):
    assert inner.bind(combo), f"нет связки {combo}"
print("связки зарегистрированы: Ctrl+v, Ctrl+V, Ctrl+Cyrillic_ve, Ctrl+Cyrillic_VE, KeyPress")

cases = [
    ("Ctrl+В (русская раскладка)", FakeEvent("Cyrillic_ve", 86, 4), True),
    ("Ctrl+в (русская, нижний регистр)", FakeEvent("Cyrillic_ve", 86, 4), True),
    ("Ctrl+V (английская)", FakeEvent("V", 86, 4), True),
    ("Ctrl+v (английская)", FakeEvent("v", 86, 4), True),
    ("просто В без Ctrl", FakeEvent("Cyrillic_ve", 86, 0), False),
    ("Ctrl+A", FakeEvent("a", 97, 4), False),
    ("Ctrl+Б", FakeEvent("Cyrillic_be", 66, 4), False),
]

for name, event, expect in cases:
    app.url_var.delete(0, "end")
    app._last_paste_ts = 0.0
    app.paste_key(event, app.paste_url)
    got = app.url_var.get()
    ok = (got == "https://vk.com/video-114734479_456244958") == expect
    print(f"{name}: вставлено={got!r} ожидалось вставка={expect} -> {'ОК' if ok else 'FAIL'}")
    assert ok

# защита от двойной вставки: второй подряд тот же keysym не должен дублировать текст
app.url_var.delete(0, "end")
app._last_paste_ts = 0.0
app.paste_key(FakeEvent("Cyrillic_ve", 86, 4), app.paste_url)
app.paste_key(FakeEvent("v", 86, 4), app.paste_url)
value = app.url_var.get()
print("защита от двойной вставки:", value, "->", "ОК" if value.count("vk.com") == 1 else "FAIL")
assert value.count("vk.com") == 1

# папка тоже принимает вставку
app.out_var.delete(0, "end")
app._last_paste_ts = 0.0
app.paste_key(FakeEvent("Cyrillic_ve", 86, 4), lambda: app.paste_into(app.out_var, "папку"))
print("папка после Ctrl+В:", app.out_var.get())
assert app.out_var.get() == "https://vk.com/video-114734479_456244958"

print("статус:", app.status_label.cget("text"))
app.root.destroy()
print("ТЕСТ ПРОЙДЕН")
