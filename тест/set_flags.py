"""Ставит флачки show_logs / queue_enabled в config.json (UTF-8, без BOM)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.config import load_config, save_config

queue = sys.argv[1].lower() == "on" if len(sys.argv) > 1 else False
logs = sys.argv[2].lower() == "on" if len(sys.argv) > 2 else False

cfg = load_config()
cfg["queue_enabled"] = queue
cfg["show_logs"] = logs
save_config(cfg)
print("queue_enabled =", cfg["queue_enabled"], "show_logs =", cfg["show_logs"])
