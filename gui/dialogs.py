"""Общие окна (диалоги): всегда поверх главного, по центру, без «провала» под основное окно."""

from __future__ import annotations

import customtkinter as ctk

from core.palette import theme_palette


def make_dialog(app, title: str, width: int, height: int):
    """Создаёт окно, которое сразу появляется поверх главного."""
    palette = theme_palette(app.theme)
    window = ctk.CTkToplevel(app.root)
    window.title(title)
    window.geometry(f"{width}x{height}")
    window.configure(background=palette["card"])

    # transient привязывает окно к главному: оно не может оказаться « underneath »
    try:
        window.transient(app.root)
    except Exception:
        pass

    # поднимаем наверх и ставим по центру главного окна
    window.lift()
    center_over_parent(app, window)
    window.after(0, lambda: (window.lift(), window.focus()))
    return window


def center_over_parent(app, window) -> None:
    """Ставит окно в центр главного окна (если экран позволяет)."""
    try:
        window.update_idletasks()
        parent = app.root
        px, py = parent.winfo_x(), parent.winfo_y()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        w = window.winfo_reqwidth()
        h = window.winfo_reqheight()
        screen_w = window.winfo_screenwidth()
        screen_h = window.winfo_screenheight()
        x = max(0, min(px + (pw - w) // 2, screen_w - w))
        y = max(0, min(py + (ph - h) // 2, screen_h - h))
        window.geometry(f"{w}x{h}+{x}+{y}")
    except Exception:
        pass


def fit_to_content(app, window, min_width: int) -> None:
    """Подгоняет окно под содержимое, чтобы низ не обрезался."""
    try:
        window.update_idletasks()
        screen_height = window.winfo_screenheight()
        needed = window.winfo_reqheight() + 24
        width = max(min_width, window.winfo_reqwidth() + 20)
        height = min(needed, int(screen_height * 0.92))
        window.geometry(f"{width}x{height}")
        window.resizable(True, needed > height)
        center_over_parent(app, window)
    except Exception:
        pass
