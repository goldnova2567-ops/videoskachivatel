"""Окно «Журнал скачиваний»: статистика и список записей. Только из GUI-потока.

Порядок сверху вниз: название журнала, подсказка, сами записи, в самом низу —
кнопка «Очистить журнал». Окно широкое, чтобы пути не обрезались.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import customtkinter as ctk

from core.config import append_log, default_out_dir
from core.history import clear_history, format_rows, history_stats, load_history
from core.palette import theme_palette
from core.utils import human_size
from gui.dialogs import fit_to_content, make_dialog, ensure_window_visible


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
    margin = palette["margin"]

    # Окно широкое: строки с полным путём должны помещаться целиком.
    screen_w = app.root.winfo_screenwidth()
    screen_h = app.root.winfo_screenheight()
    width = max(app.s(720), min(int(screen_w * 0.72), app.s(1100)))

    window = make_dialog(app, "Журнал скачиваний", width, app.s(480))
    window.configure(fg_color=palette["bg"])
    window._clear_stage = 0

    def render() -> None:
        """Рисует окно целиком: название → подсказка → записи → низ с кнопкой."""
        for widget in window.winfo_children():
            widget.destroy()

        # --- 1. самый верх: название журнала
        ctk.CTkLabel(window, text="📼 Журнал скачиваний", font=app.font(18, True),
                     text_color=palette["text"]).pack(fill="x", padx=app.s(margin),
                      pady=(app.s(12), app.s(2)))

        # --- 2. сразу под названием: подсказка и статистика
        note = ctk.CTkLabel(window, text="Нажми на строку — открою папку этого файла и выделю его",
                            font=app.font(11), text_color=palette["muted"], justify="left",
                            wraplength=width - app.s(2 * margin + 8))
        note.pack(fill="x", padx=app.s(margin), pady=(0, app.s(2)))

        total, size = history_stats()
        ctk.CTkLabel(window, text=f"Всего записей: {total} · размер {human_size(size) or '0'}",
                     font=app.font(10), text_color=palette["muted"], justify="left",
                     wraplength=width - app.s(2 * margin + 8)).pack(fill="x", padx=app.s(margin),
                      pady=(0, app.s(8)))

        # --- 3. сами записи журнала
        rows = format_rows()
        if not rows:
            body = ctk.CTkFrame(window, corner_radius=12, fg_color=palette["card"], height=app.s(90))
            body.pack(fill="x", padx=app.s(margin), pady=(0, app.s(6)))
            body.pack_propagate(False)
            ctk.CTkLabel(body, text="История пуста или отключена", font=app.font(13),
                         text_color=palette["muted"]).pack(expand=True)
        else:
            # высота под содержимое, но не больше половины экрана
            body_height = min(int(screen_h * 0.62), app.s(560),
                              len(rows) * app.s(62) + app.s(18))
            scroll = ctk.CTkScrollableFrame(window, width=width - app.s(2 * margin),
                                           height=body_height, fg_color=palette["inner"],
                                           corner_radius=12)
            scroll.pack(fill="both", expand=True, padx=app.s(margin), pady=(0, app.s(6)))
            scroll.columnconfigure(2, weight=1)

            # сколько места остаётся названию, если забрать фиксированные колонки
            fixed = app.s(80 + 92 + 86 + 66) + app.s(40)
            title_wrap = max(app.s(200), width - app.s(2 * margin) - app.s(24) - fixed)

            rows_frames: list[ctk.CTkFrame] = []

            def make_clickable(widget, record_path: str) -> None:
                """Строка журнала открывается по нажатию: папка файла + выделение файла."""

                def on_click(_event) -> None:
                    note.configure(text=reveal_file(record_path))

                try:
                    widget.bind("<Button-1>", on_click)
                except Exception:
                    pass

            for index, (date, title, site, kind, path, row_size) in enumerate(rows):
                row = ctk.CTkFrame(scroll, corner_radius=8, fg_color=palette["card"],
                                   border_width=1, border_color=palette["border"], cursor="hand2")
                row.grid(row=index, column=0, sticky="nsew", padx=app.s(6), pady=app.s(5))
                row.grid_columnconfigure(2, weight=1)

                kind_label = ctk.CTkLabel(row, text=kind, font=app.font(11, True),
                                         text_color=palette["accent_light"], width=app.s(80),
                                         cursor="hand2")
                kind_label.grid(row=0, column=0, sticky="w", padx=app.s(8), pady=(app.s(6), 2))

                date_label = ctk.CTkLabel(row, text=date, font=app.font(10), text_color=palette["muted"],
                                         width=app.s(92), cursor="hand2")
                date_label.grid(row=0, column=1, sticky="w", padx=app.s(6), pady=(app.s(6), 2))

                title_label = ctk.CTkLabel(row, text=title, font=app.font(12, True),
                                          text_color=palette["text"], justify="left",
                                          wraplength=title_wrap, cursor="hand2")
                title_label.grid(row=0, column=2, sticky="w", padx=app.s(6), pady=(app.s(6), 2))

                site_label = ctk.CTkLabel(row, text=site, font=app.font(10), text_color=palette["muted"],
                                         width=app.s(86), cursor="hand2")
                site_label.grid(row=0, column=3, sticky="w", padx=app.s(6), pady=(app.s(6), 2))

                size_label = ctk.CTkLabel(row, text=row_size, font=app.font(10), text_color=palette["green"],
                                         width=app.s(66), cursor="hand2")
                size_label.grid(row=0, column=4, sticky="e", padx=app.s(8), pady=(app.s(6), 2))

                if path:
                    path_label = ctk.CTkLabel(row, text=path, font=app.font(9), text_color=palette["muted"],
                                             justify="left", wraplength=width - app.s(2 * margin + 30),
                                             cursor="hand2")
                    path_label.grid(row=1, column=0, columnspan=5, sticky="w", padx=app.s(8),
                                    pady=(0, app.s(6)))

                # нажатие работает по всей строке: по рамке и по каждому элементу внутри
                for widget in [row] + row.winfo_children():
                    make_clickable(widget, path)

                rows_frames.append(row)

            window.history_rows = rows_frames

        # --- 4. самый низ: кнопка очистить журнал
        footer = ctk.CTkFrame(window, corner_radius=12, fg_color=palette["card"], height=app.s(52))
        footer.pack(side="bottom", fill="x", padx=app.s(margin), pady=(app.s(4), app.s(margin)))
        footer.pack_propagate(False)

        clear_btn = ctk.CTkButton(footer, text="Очистить журнал", width=app.s(200), height=app.s(36),
                                  corner_radius=8, fg_color=palette["idle"],
                                  hover_color=palette["accent_soft"], text_color=palette["text"],
                                  font=app.font(11, True),
                                  command=lambda: clear_journal(note, clear_btn))
        clear_btn.pack(side="left", padx=app.s(12), pady=app.s(8))

        if total == 0:
            clear_btn.configure(state="disabled")

        ctk.CTkLabel(footer, text="Журнал хранится в data\\history.json", font=app.font(9),
                     text_color=palette["muted"]).pack(side="right", padx=app.s(12))

        fit_to_content(app, window, width)
        ensure_window_visible(window)

    def clear_journal(note_widget, button_widget) -> None:
        """Очистка с подтверждением: первый нажим — спросить, второй — удалить."""
        total_now, _ = history_stats()
        if total_now == 0:
            return
        if getattr(window, "_clear_stage", 0) == 0:
            window._clear_stage = 1
            button_widget.configure(text="Точно очистить? Нажми ещё раз")
            note_widget.configure(
                text=f"Удалю {total_now} записей из журнала. Нажми кнопку ещё раз, чтобы подтвердить.")
            return

        removed = clear_history()
        window._clear_stage = 0
        append_log(f"Журнал скачиваний очищен: убрано {removed} записей")
        render()

    render()
    return window
