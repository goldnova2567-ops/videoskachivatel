"""Проверяем, что все кнопки нижнего ряда видны при масштабе 1.2."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import App

app = App()
app.set_scale(1.2)
for _ in range(20):
    app.root.update()

actions = app.download_btn.master
print("frame:", actions.winfo_width(), actions.winfo_height())
for widget in actions.winfo_children():
    text = widget.cget("text") if "text" in dir(widget) else ""
    print(f"{widget.__class__.__name__:<18} {text!r:<20} w={widget.winfo_width()} h={widget.winfo_height()} x={widget.winfo_x()} y={widget.winfo_y()}")
app.root.destroy()
