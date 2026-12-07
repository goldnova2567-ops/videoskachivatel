"""Правовая информация в интерфейсе: окно согласия при первом запуске и справка «⚖ Права».

Как это работает:
  - при первом запуске (пока в конфиге нет `legal_accepted`) открывается окно с условиями;
  - без согласия кнопка «Скачать» не запускает загрузку;
  - в любой момент можно открыть справку кнопкой «⚖ Права» в шапке или кнопкой
    «Правовая информация» в разделе настроек «О программе»;
  - полный текст лежит в файле `Правовая-информация.md` рядом с программой.
"""

from __future__ import annotations

import os
from pathlib import Path

import customtkinter as ctk

from core.config import append_log
from core.legal import (DISCLAIMER_TEXT, DISCLAIMER_TITLE, SHORT_NOTICE, accept,
                        document_path, is_accepted)
from core.palette import theme_palette
from gui.dialogs import fit_to_content, make_dialog


def legal_document_path() -> Path:
    """Файл с полным текстом правовой информации; создаётся, если его нет."""
    return document_path()


def show_legal_dialog(app, mode: str = "info") -> None:
    """Показывает правовую информацию.

    mode="first" — первое знакомство: кнопки «Принять» и «Не принимаю».
    mode="info"  — справка из меню: полный текст, ссылка на файл и «Принять».
    """
    palette = theme_palette(app.theme)
    window = make_dialog(app, DISCLAIMER_TITLE, app.s(520), app.s(560))
    app.legal_window = window

    ctk.CTkLabel(window, text=DISCLAIMER_TITLE, font=app.font(16, True),
                 text_color=palette["text"]).pack(fill="x", padx=14, pady=(12, 4))

    panel = ctk.CTkFrame(window, corner_radius=10, fg_color=palette["inner"])
    panel.pack(fill="both", expand=True, padx=14, pady=(0, 6))
    ctk.CTkLabel(panel, text=DISCLAIMER_TEXT, font=app.font(11), text_color=palette["text"],
                 justify="left", wraplength=app.s(460)).pack(fill="x", padx=12, pady=10)

    row = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["card"])
    row.pack(fill="x", padx=14, pady=(0, 12))

    def on_accept() -> None:
        accept()
        append_log("Правовая информация принята пользователем")
        try:
            window.destroy()
        except Exception:
            pass
        app.set_status("Правовая информация принята — можно качать")

    def on_decline() -> None:
        append_log("Правовая информация не принята: приложение закрыто")
        try:
            app.root.destroy()
        except Exception:
            pass

    def open_doc() -> None:
        path = legal_document_path()
        try:
            os.startfile(str(path))
        except Exception as exc:
            app.set_status(f"Не открыл файл правовой информации: {exc}")

    if mode == "first":
        ctk.CTkButton(row, text="Принять и работать", width=app.s(170), height=app.s(34),
                      corner_radius=8, fg_color=palette["accent"], hover_color=palette["accent_soft"],
                      text_color="#ffffff", font=app.font(12, True), command=on_accept).pack(
            side="left", padx=6, pady=6)
        ctk.CTkButton(row, text="Не принимаю", width=app.s(130), height=app.s(34),
                      corner_radius=8, fg_color=palette["neutral"], hover_color=palette["neutral_soft"],
                      text_color=palette["text"], font=app.font(11), command=on_decline).pack(
            side="left", padx=6, pady=6)
    else:
        ctk.CTkButton(row, text="Принять", width=app.s(120), height=app.s(34), corner_radius=8,
                      fg_color=palette["accent"], hover_color=palette["accent_soft"],
                      text_color="#ffffff", font=app.font(12, True), command=on_accept).pack(
            side="left", padx=6, pady=6)
        ctk.CTkButton(row, text="Полный текст (.md)", width=app.s(160), height=app.s(34),
                      corner_radius=8, fg_color=palette["idle"], hover_color=palette["accent_soft"],
                      text_color=palette["text"], font=app.font(11), command=open_doc).pack(
            side="left", padx=6, pady=6)
        ctk.CTkButton(row, text="Закрыть", width=app.s(100), height=app.s(34), corner_radius=8,
                      fg_color=palette["neutral"], hover_color=palette["neutral_soft"],
                      text_color=palette["text"], font=app.font(11), command=window.destroy).pack(
            side="left", padx=6, pady=6)

    fit_to_content(app, window, app.s(520))


def legal_hint() -> str:
    """Короткое напоминание: его можно показать в статусе, консоли или окне установщика."""
    return SHORT_NOTICE