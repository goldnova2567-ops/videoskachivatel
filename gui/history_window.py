"""Окно «Журнал скачиваний»: статистика и список записей. Только из GUI-потока."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import customtkinter as ctk

from core.config import default_out_dir
from core.history import format_rows, history_stats, load_history
from core.palette import theme_palette
from core.utils import human_size
from gui.dialogs import fit_to_content, make_dialog


def _folder_to_open() -> str:
    """Папка для запаса: где лежит последняя запись, иначе папка скачивания."""
    for rec in load_history():
        parent = Path(rec.get("path") or "").parent
        if parent.is_dir():
            return str(parent)
    return default_out_dir()


def reveal_file(path: str) -> str:
    """Открывает папку конкретного файла и выделяет сам файл в Проводнике.

    Видео могут лежать в разных каталогах, поэтому вместо общей кнопки
    «Открыть папку» действие привязано к строке журнала: Explorer открывает
    папку этого файла и подсвечивает его (`explorer.exe /select,<path>`).
    Возвращает текст подсказки для окна.
    """
    file = Path(path or "")
    if not str(file):
        try:
            os.startfile(_folder_to_open())
            return "В записи нет пути — открыл папку скачивания"
        except Exception as exc:
            return f"Не открыл папку: {exc}"

    if file.is_file():
        try:
            # /select,<path> открывает папку и показывает файл внутри неё
            subprocess.Popen(["explorer.exe", f"/select,{file}"])
            return f"Показал файл в папке: {file}"
        except Exception as exc:
            try:
                os.startfile(str(file.parent))
                return f"Открыл папку: {file.parent}"
            except Exception:
                return f"Не открыл папку: {exc}"

    parent = file.parent
    if parent.is_dir():
        try:
            os.startfile(str(parent))
            return f"Файла уже нет, открыл его папку: {parent}"
        except Exception as exc:
            return f"Не открыл папку: {exc}"
    return "Файл не найден: " + str(file)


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

    # подсказка: действие привязано к каждой строке, а не к общей кнопке
    bar = ctk.CTkFrame(window, corner_radius=10, fg_color=palette["inner"])
    bar.pack(fill="x", padx=app.s(palette["margin"]), pady=(0, app.s(8)))
    bar.pack_propagate(False)
    note = ctk.CTkLabel(bar, text="Нажми на строку — открою папку этого файла и выделю его",
                        font=app.font(10), text_color=palette["muted"])
    note.pack(side="left", padx=app.s(12), pady=app.s(8))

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
    rows_frames: list[ctk.CTkFrame] = []

    def make_clickable(widget, record_path: str) -> None:
        """Строка журнала открывается по нажатию: папка файла + выделение файла."""

        def on_click(_event) -> None:
            note.configure(text=reveal_file(record_path))

        try:
            widget.bind("<Button-1>", on_click)
        except Exception:
            pass

    for index, (date, title, site, kind, path, size) in enumerate(rows):
        row = ctk.CTkFrame(scroll, corner_radius=8, fg_color=palette["card"],
                           border_width=1, border_color=palette["border"], cursor="hand2")
        row.grid(row=index, column=0, sticky="nsew", padx=app.s(6), pady=app.s(5))
        row.grid_columnconfigure(2, weight=1)

        kind_label = ctk.CTkLabel(row, text=kind, font=app.font(11, True),
                                  text_color=palette["accent_light"], width=app.s(84), cursor="hand2")
        kind_label.grid(row=0, column=0, sticky="w", padx=app.s(8), pady=(app.s(6), 2))

        date_label = ctk.CTkLabel(row, text=date, font=app.font(10), text_color=palette["muted"],
                                  width=app.s(92), cursor="hand2")
        date_label.grid(row=0, column=1, sticky="w", padx=app.s(6), pady=(app.s(6), 2))

        title_label = ctk.CTkLabel(row, text=title, font=app.font(12, True), text_color=palette["text"],
                                   justify="left", wraplength=app.s(300), cursor="hand2")
        title_label.grid(row=0, column=2, sticky="w", padx=app.s(6), pady=(app.s(6), 2))

        site_label = ctk.CTkLabel(row, text=site, font=app.font(10), text_color=palette["muted"],
                                  width=app.s(84), cursor="hand2")
        site_label.grid(row=0, column=3, sticky="w", padx=app.s(6), pady=(app.s(6), 2))

        size_label = ctk.CTkLabel(row, text=size, font=app.font(10), text_color=palette["green"],
                                  width=app.s(62), cursor="hand2")
        size_label.grid(row=0, column=4, sticky="e", padx=app.s(8), pady=(app.s(6), 2))

        if path:
            path_label = ctk.CTkLabel(row, text=path, font=app.font(9), text_color=palette["muted"],
                                      justify="left", wraplength=app.s(620), cursor="hand2")
            path_label.grid(row=1, column=0, columnspan=5, sticky="w", padx=app.s(8), pady=(0, app.s(6)))

        # нажатие работает по всей строке: по рамке и по каждому элементу внутри
        for widget in [row] + row.winfo_children():
            make_clickable(widget, path)

        rows_frames.append(row)

    window.history_rows = rows_frames

    fit_to_content(app, window, app.s(620))
    return window
