"""Окно «Журнал скачиваний»: статистика и список записей. Только из GUI-потока."""

from __future__ import annotations

import os
from pathlib import Path

import customtkinter as ctk

from core.config import default_out_dir
from core.history import format_rows, history_stats, load_history
from core.palette import theme_palette
from core.utils import human_size
from gui.dialogs import fit_to_content, make_dialog


def _folder_to_open() -> str:
    """Папка для кнопки «Открыть папку»: где лежит последняя запись, иначе папка скачивания."""
    for rec in load_history():
        parent = Path(rec.get("path") or "").parent
        if parent.is_dir():
            return str(parent)
    return default_out_dir()


def show_history_window(app) -> ctk.CTkToplevel:
    """Открывает окно журнала в теме приложения. Возвращает окно."""
    palette = theme_palette(app.theme)
    window = make_dialog(app, "Журнал скачиваний", app.s(760), app.s(560))
    window.configure(fg_color=palette["bg"])

    # шапка: заголовок и статистика
    header = ctk.CTkFrame(window, corner_radius=12, fg_color=palette["card"])
    header.pack(fill="x", padx=app.s(palette["margin"]), pady=(app.s(12), app.s(6)))
    header.pack_propagate(False)
    ctk.CTkLabel(header, text="📼 Журнал скачиваний", font=app.font(17, True),
                 text_color=palette["text"]).pack(side="left", padx=app.s(12), pady=app.s(10))
    total, size = history_stats()
    ctk.CTkLabel(header, text=f"Всего: {total} · Размер: {human_size(size) or '0'}", font=app.font(11),
                 text_color=palette["muted"]).pack(side="right", padx=app.s(12))

    # кнопки и подсказка
    bar = ctk.CTkFrame(window, corner_radius=10, fg_color=palette["inner"])
    bar.pack(fill="x", padx=app.s(palette["margin"]), pady=(0, app.s(8)))
    bar.pack_propagate(False)
    note = ctk.CTkLabel(bar, text="", font=app.font(10), text_color=palette["muted"])
    note.pack(side="left", padx=app.s(12), pady=app.s(8))
    ctk.CTkButton(bar, text="Открыть папку", width=app.s(140), height=app.s(32), corner_radius=8,
                  fg_color=palette["idle"], hover_color=palette["accent_soft"],
                  text_color=palette["button_text"], font=app.font(11),
                  command=lambda: open_folder()).pack(side="right", padx=app.s(10))

    def open_folder() -> None:
        try:
            os.startfile(_folder_to_open())
        except Exception as exc:
            note.configure(text=f"Не открыл папку: {exc}")

    # список записей
    body = ctk.CTkFrame(window, corner_radius=12, fg_color=palette["card"])
    body.pack(fill="both", expand=True, padx=app.s(palette["margin"]), pady=(0, app.s(palette["margin"])))

    rows = format_rows()
    if not rows:
        ctk.CTkLabel(body, text="История пуста или отключена", font=app.font(13),
                     text_color=palette["muted"]).pack(padx=app.s(16), pady=app.s(22))
        fit_to_content(app, window, app.s(620))
        return window

    scroll = ctk.CTkScrollableFrame(body, fg_color=palette["inner"], corner_radius=10)
    scroll.pack(fill="both", expand=True, padx=app.s(10), pady=app.s(10))
    scroll.columnconfigure(2, weight=1)

    for index, (date, title, site, kind, path, size) in enumerate(rows):
        row = ctk.CTkFrame(scroll, corner_radius=8, fg_color=palette["card"],
                           border_width=1, border_color=palette["border"])
        row.grid(row=index, column=0, sticky="nsew", padx=app.s(6), pady=app.s(5))
        row.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(row, text=kind, font=app.font(11, True), text_color=palette["accent_light"],
                     width=app.s(84)).grid(row=0, column=0, sticky="w", padx=app.s(8), pady=(app.s(6), 2))
        ctk.CTkLabel(row, text=date, font=app.font(10), text_color=palette["muted"],
                     width=app.s(92)).grid(row=0, column=1, sticky="w", padx=app.s(6), pady=(app.s(6), 2))
        ctk.CTkLabel(row, text=title, font=app.font(12, True), text_color=palette["text"],
                     justify="left", wraplength=app.s(300)).grid(row=0, column=2, sticky="w",
                                                                  padx=app.s(6), pady=(app.s(6), 2))
        ctk.CTkLabel(row, text=site, font=app.font(10), text_color=palette["muted"],
                     width=app.s(84)).grid(row=0, column=3, sticky="w", padx=app.s(6), pady=(app.s(6), 2))
        ctk.CTkLabel(row, text=size, font=app.font(10), text_color=palette["green"],
                     width=app.s(62)).grid(row=0, column=4, sticky="e", padx=app.s(8), pady=(app.s(6), 2))

        if path:
            ctk.CTkLabel(row, text=path, font=app.font(9), text_color=palette["muted"],
                         justify="left", wraplength=app.s(620)).grid(row=1, column=0, columnspan=5,
                                                                    sticky="w", padx=app.s(8), pady=(0, app.s(6)))

    fit_to_content(app, window, app.s(620))
    return window
