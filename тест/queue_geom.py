"""Проверка геометрии панели очереди (почему rows прижимаются вниз)."""
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import customtkinter as ctk
from app import App, DATA_DIR, load_config, save_config

cfg = load_config()
cfg["queue_enabled"] = True
save_config(cfg)

app = App()
app.root.update_idletasks()
app.root.update()

preview = None
for child in app.root.winfo_children():
    if getattr(app, "queue_view", None) and child is getattr(app, "queue_view", None):
        preview = child

print("queue_view:", app.queue_view.winfo_width(), app.queue_view.winfo_height())
app.add_links(["https://vk.com/a", "https://vk.com/b"])
for _ in range(30):
    app.root.update()
    time.sleep(0.05)

print("детки queue_view:")
for child in app.queue_view.winfo_children():
    print("  ", type(child).__name__, child.winfo_width(), child.winfo_height(),
          child.winfo_x(), child.winfo_y())

if hasattr(app, "queue_list"):
    print("queue_list:", app.queue_list.winfo_width(), app.queue_list.winfo_height())
    for child in app.queue_list.winfo_children():
        print("   child", type(child).__name__, child.winfo_width(), child.winfo_height(),
              child.winfo_x(), child.winfo_y())

app.root.destroy()
