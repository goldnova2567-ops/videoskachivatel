"""Проверка: анимация звёзд включается сразу после смены темы на «Космос»."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import App

app = App()
app.root.update()
print("тема:", app.theme, "звёзд:", len(app.stars))

app.set_theme("Космос")
for _ in range(60):
    app.root.update()
time.sleep(1.2)
for _ in range(60):
    app.root.update()
print("тема:", app.theme, "звёзд:", len(app.stars), "комета:", app.comet)

app.set_theme("Светлая")
time.sleep(1.0)
for _ in range(60):
    app.root.update()
print("тема:", app.theme, "звёзд:", len(app.stars))

app.set_theme("Хайп")
app.set_scale(1.0)
app.root.destroy()
print("итог:", app.theme, app.scale)
