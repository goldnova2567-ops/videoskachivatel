"""Скриншоты интерфейса 2.2 (главное окно, настройки, раздел История, окно установки)."""
import sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from PIL import ImageGrab
from gui.app import App
import gui.install_dialog as ID

OUT = pathlib.Path(__file__).resolve().parent.parent / "скриншоты"
made = []


def crop(name, win):
    win.lift()
    for _ in range(4):
        win.update_idletasks()
        win.update()
        time.sleep(1.2)
    x, y = win.winfo_x(), win.winfo_y()
    w, h = win.winfo_width(), win.winfo_height()
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
    img.save(OUT / name)
    print(name, img.size)


def wrap_make(app, title, w, h):
    win = _orig(app, title, w, h)
    made.append((title, win))
    return win


_orig = ID.make_dialog
ID.make_dialog = wrap_make

app = App()
time.sleep(3)
crop("exe_main_2.2.png", app.root)
app.open_settings()
crop("exe_settings_2.2.png", app.settings_window)
app.set_section("История")
crop("exe_history_2.2.png", app.settings_window)
app.set_section("Установка")
crop("exe_install_section_2.2.png", app.settings_window)
app.open_install_dialog()
if made:
    crop("exe_install_2.2.png", made[-1][1])
app.root.destroy()
print("done")
