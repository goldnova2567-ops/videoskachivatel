"""Меряем естественную высоту контента окна при разных масштабах."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import customtkinter as ctk
from app import App

lines = []
for scale in (0.8, 1.0, 1.3, 1.6):
    app = App()
    app.scale = scale
    app.rebuild_ui()
    app.root.update_idletasks()
    parts = []
    for child in app.root.winfo_children():
        try:
            parts.append(f"{child.winfo_reqwidth()}x{child.winfo_reqheight()}")
        except Exception:
            pass
    lines.append(f"scale {scale}: window={app.window_size()} req={app.root.winfo_reqwidth()}x{app.root.winfo_reqheight()} children={parts}")
    app.root.destroy()

Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\size_report.txt").write_text("\n".join(lines), encoding="utf-8")
print("ok")
