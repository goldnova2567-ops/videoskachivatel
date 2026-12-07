"""Общие окна (диалоги): всегда поверх главного, по центру, без «провала» под основное окно.

Важно: customtkinter 6 меняет цвет заголовка окна через withdraw()/deiconify(). При быстрой
смене темы (а вместе с ней — appearance_mode) окно успевает спрятаться и остаётся скрытым:
пользователь нажимает «⚙ Настройки» — окна нет. Здесь трюк отключён, цвет заголовка ставится
напрямую через DWM, без скрытия окна.
"""

from __future__ import annotations

import ctypes
from ctypes import c_int

import customtkinter as ctk

from core.brand import apply_window_icon
from core.palette import theme_palette

# Отключаем «спрячь окно, чтобы перекрасить заголовок» — источник бага с невидимыми окнами.
ctk.CTkToplevel._deactivate_windows_window_header_manipulation = True
ctk.CTk._deactivate_windows_window_header_manipulation = True


def set_titlebar_color(window, dark: bool) -> None:
    """Тёмный или светлый заголовок окна без withdraw/deiconify."""
    if not hasattr(ctypes, "windll"):
        return
    try:
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            return
        value = c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE, вариант до 20H1
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)) == 0:
                break
    except Exception:
        pass


def ensure_window_visible(window) -> None:
    """Если окно вдруг осталось скрытым — показать его и поднять наверх."""
    try:
        if window.state() != "normal":
            window.deiconify()
        window.lift()
    except Exception:
        pass


def make_dialog(app, title: str, width: int, height: int):
    """Создаёт окно, которое сразу появляется поверх главного."""
    palette = theme_palette(app.theme)
    window = ctk.CTkToplevel(app.root)
    window.title(title)
    window.geometry(f"{width}x{height}")
    window.configure(fg_color=palette["card"])
    apply_window_icon(window)  # значок логотипа вместо стандартной иконки ctk
    set_titlebar_color(window, palette.get("mode", "dark") == "dark")

    # transient привязывает окно к главному: оно не может оказаться « underneath »
    try:
        window.transient(app.root)
    except Exception:
        pass

    ensure_window_visible(window)
    window.lift()
    center_over_parent(app, window, width, height)
    window.after(0, lambda: (ensure_window_visible(window), window.lift(), window.focus()))
    return window


def center_over_parent(app, window, width: int | None = None, height: int | None = None) -> None:
    """Ставит окно в центр главного окна (если экран позволяет).

    Размер берётся не из «запрошенного» размера пустого окна (иначе окно сжимается
    до содержимого и часть текста обрезается), а из заявленного, если он больше.
    """
    try:
        window.update_idletasks()
        parent = app.root
        px, py = parent.winfo_x(), parent.winfo_y()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        w = max(window.winfo_reqwidth(), width or 0)
        h = max(window.winfo_reqheight(), height or 0)
        screen_w = window.winfo_screenwidth()
        screen_h = window.winfo_screenheight()
        x = max(0, min(px + (pw - w) // 2, screen_w - w))
        y = max(0, min(py + (ph - h) // 2, screen_h - h))
        window.geometry(f"{w}x{h}+{x}+{y}")
    except Exception:
        pass


def fit_to_content(app, window, min_width: int) -> None:
    """Подгоняет окно под содержимое, чтобы низ не обрезался.

    Размер передаётся в center_over_parent явно: иначе окно сжимается до
    «запрошенного» (узкого) и текст в нём обрезается.
    """
    try:
        window.update_idletasks()
        screen_height = window.winfo_screenheight()
        screen_width = window.winfo_screenwidth()
        needed = window.winfo_reqheight() + 24
        width = max(min_width, window.winfo_reqwidth() + 20)
        width = min(width, int(screen_width * 0.95))
        height = min(needed, int(screen_height * 0.92))
        window.geometry(f"{width}x{height}")
        window.resizable(True, needed > height)
        center_over_parent(app, window, width, height)
        ensure_window_visible(window)
    except Exception:
        pass
