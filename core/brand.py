"""Логотип и иконки приложения: где лежат файлы и как получить картинку.

Файлы (папка `assets` рядом с app.py):
  - `logo.ico` — иконка exe и ярлыка (16…256 px, 32 бит);
  - `logo-16.png`, `logo-32.png`, `logo-48.png`, `logo-64.png`,
    `logo-128.png`, `logo-256.png`, `logo-512.png`, `logo-1024.png` — логотип.

В собранном exe папка `assets` попадает внутрь временной папки `_MEIPASS`
(её добавляет `.spec` через `datas`), поэтому путь берём через `assets_dir()`.
Если Pillow или файл недоступны, `logo_image()` возвращает None — интерфейс
в этом случае остаётся без картинки, но работает.
"""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

from core.config import app_root

ICON_NAME = "logo.ico"
LOGO_SIZES = (16, 32, 48, 64, 128, 256, 512, 1024)


def assets_dir() -> Path:
    """Папка assets: в exe — внутри _MEIPASS, в исходниках — рядом с app.py."""
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        if (meipass / "assets").is_dir():
            return meipass / "assets"
    return app_root() / "assets"


def icon_path() -> Path:
    """Файл иконки exe/ярлыка."""
    return assets_dir() / ICON_NAME


def logo_path(px: int) -> Path:
    """Файл логотипа, ближайший по размеру к нужному."""
    here = assets_dir()
    available = [n for n in LOGO_SIZES if (here / f"logo-{n}.png").is_file()]
    if not available:
        return here / ICON_NAME
    return here / f"logo-{min(available, key=lambda n: abs(n - px))}.png"


@lru_cache(maxsize=8)
def logo_image(px: int):
    """Изображение логотипа нужного размера (PIL) или None, если его нельзя получить."""
    px = max(8, int(px))
    try:
        from PIL import Image

        with Image.open(logo_path(px)) as image:
            return image.convert("RGBA").resize((px, px), Image.LANCZOS)
    except Exception:
        return None


def apply_window_icon(window) -> bool:
    """Значок логотипа в заголовке окна.

    Windows: customtkinter сам ставит свою синюю иконку через `iconbitmap`,
    поэтому здесь вызываем `iconbitmap` раньше, чем это делает ctk (он делает
    это только если пользователь сам не вызывал `iconbitmap`).
    Linux/macOS: `iconbitmap` не работает, там пробуем `wm_iconphoto`.
    Если файлов нет — возвращаем False, окно остаётся со стандартной иконкой.
    """
    try:
        path = icon_path()
        if path.is_file():
            window.iconbitmap(str(path))
            return True
    except Exception:
        pass
    try:
        import tkinter as tk

        png = logo_path(32)
        if png.is_file():
            window.wm_iconphoto(False, tk.PhotoImage(file=str(png)))
            return True
    except Exception:
        pass
    return False
