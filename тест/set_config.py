"""Ставит тему/масштаб в config.json (аккуратно, UTF-8) и снимает окно exe."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import DATA_DIR

theme = sys.argv[1] if len(sys.argv) > 1 else "Хайп"
scale = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0

cfg_path = DATA_DIR / "config.json"
cfg = {}
if cfg_path.exists():
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        cfg = {}

cfg.pop("last_url", None)
cfg["cookies_source"] = "не нужны"
cfg["cookies_file"] = ""
cfg["out_dir"] = str(Path(r"F:\AI\12-Приложения\Видеоскачиватель\Скачанное"))
cfg["theme"] = theme
cfg["scale"] = scale

cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
print(cfg_path.read_text(encoding="utf-8"))
