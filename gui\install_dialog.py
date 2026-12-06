"""Установка приложения: выбор папки, ярлык, файл удаления, надёжная перезапись."""

from __future__ import annotations

import threading
from pathlib import Path

import customtkinter as ctk

from core.config import APP_NAME, APP_VERSION, load_config, save_config
from core.installer import (
    default_install_dir,
    display_install_path,
    install,
    is_installed,
    normalize_install_path,
    system_requirements,
    uninstall,
)
from core.palette import theme_palette
from gui.dialogs import fit_to_content, make_dialog


class InstallMixin:
    """Диалог установки/удаления и проверка «установлено ли»."""

    def maybe_ask_install(self) -> None:
        """При первом запуске спрашиваем, установить ли приложение."""
        cfg = load_config()
        if cfg.get("install_asked"):
            return
        cfg["install_asked"] = True
        save_config(cfg)
        self.open_install_dialog(first=True)

    def open_install_dialog(self, first: bool = False) -> None:
        cfg = load_config()
        palette = theme_palette(self.theme)
        window = make_dialog(self, "Установка Видеоскачивателя", self.s(480), self.s(430))

        ctk.CTkLabel(window, text=f"{APP_NAME} {APP_VERSION}", font=self.font(16, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(12, 4))

        if first:
            intro = (
                "Программа запущена из папки с файлами. Можно установить её как обычную "
                "программу: скопируем файл в выбранную папку, создадим ярлык на рабочем "
                "столе и папку для видео. Из интернета ничего не скачивается, права "
                "администратора не нужны."
            )
        else:
            intro = (
                "Установка копирует программу в выбранную папку, создаёт ярлык и папку "
                "для видео. Если программа уже установлена — файлы обновятся на месте."
            )
        ctk.CTkLabel(window, text=intro, font=self.font(11), text_color=palette["text"],
                     justify="left", wraplength=self.s(430)).pack(fill="x", padx=14)

        # --- путь установки
        ctk.CTkLabel(window, text="Папка установки", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(10, 2))
        path_row = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["inner"])
        path_row.pack(fill="x", padx=14, pady=(0, 4))
        self.install_path_var = ctk.CTkEntry(path_row, height=self.s(34), fg_color=palette["card"],
                                            border_color=palette["border"], text_color=palette["text"])
        self.install_path_var.insert(0, cfg.get("install_dir") or str(default_install_dir()))
        self.install_path_var.pack(side="left", fill="x", expand=True, padx=8, pady=6)

        self.install_hint = ctk.CTkLabel(window, text="", font=self.font(10),
                                        text_color=palette["muted"], justify="left",
                                        wraplength=self.s(430))
        self.install_hint.pack(fill="x", padx=14)

        def refresh_hint() -> None:
            typed = self.install_path_var.get()
            target = normalize_install_path(typed)
            shown = display_install_path(typed)
            if str(target) != str(Path(shown)):
                self.install_hint.configure(
                    text=f"Будет создана папка: {target}  (в корне диска приложение "
                        "кладёт свою папку «Видеоскачиватель»)"
                )
            else:
                self.install_hint.configure(text=f"Файлы и видео будут здесь: {target}")

        self.install_path_var.bind("<KeyRelease>", lambda _event: refresh_hint())
        refresh_hint()

        # --- требования к системе
        ctk.CTkLabel(window, text="Требования к системе", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(10, 2))
        ctk.CTkLabel(window, text=system_requirements(), font=self.font(10),
                     text_color=palette["muted"], justify="left", wraplength=self.s(430)).pack(fill="x", padx=14)

        # --- кнопки
        buttons = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["inner"])
        buttons.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkButton(buttons, text="Установить", width=self.s(170), height=self.s(36), corner_radius=10,
                      fg_color=palette["accent"], hover_color=palette["accent_soft"], text_color="#ffffff",
                      font=self.font(12, True), command=lambda: self.do_install(window)).pack(side="left", padx=6, pady=6)
        ctk.CTkButton(buttons, text="Не сейчас", width=self.s(120), height=self.s(36), corner_radius=10,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"], text_color=palette["text"],
                      font=self.font(11), command=window.destroy).pack(side="left", padx=6, pady=6)

        self.install_note = ctk.CTkLabel(window, text="", font=self.font(10),
                                        text_color=palette["green"], justify="left", wraplength=self.s(430))
        self.install_note.pack(fill="x", padx=14, pady=(0, 8))

        fit_to_content(self, window, self.s(480))

    def do_install(self, window) -> None:
        target = normalize_install_path(self.install_path_var.get())
        if getattr(self, "install_busy", False):
            return
        self.install_busy = True
        self.install_note.configure(text="Устанавливаю…")

        def worker() -> None:
            try:
                ok, message, path = install(str(target))
            except Exception as exc:
                ok, message, path = False, f"Установка не прошла: {exc}", target
            self.jobs.put(("install_result", ok, message, str(path)))

        threading.Thread(target=worker, daemon=True).start()

    def install_here(self) -> None:
        """Установка прямо из раздела «Установка» настроек (с кнопкой «Обзор…»)."""
        entry = getattr(self, "install_path_entry", None)
        raw = entry.get() if entry is not None else ""
        target = normalize_install_path(raw or default_install_dir())
        if getattr(self, "install_busy", False):
            return
        self.install_busy = True
        self.set_status(f"Устанавливаю в {display_install_path(target)}…")

        def worker() -> None:
            try:
                ok, message, path = install(str(target))
            except Exception as exc:
                ok, message, path = False, f"Установка не прошла: {exc}", target
            self.jobs.put(("install_result", ok, message, str(path)))

        threading.Thread(target=worker, daemon=True).start()

    def do_uninstall(self) -> None:
        ok, message = uninstall()
        self.set_status(message)
        if ok:
            self.install_note_configure_safe(f"Удаление запущено. Приложение закроется через 3 секунды.")
            self.root.after(3000, self.root.destroy)

    def install_note_configure_safe(self, text: str) -> None:
        note = getattr(self, "install_note", None)
        if note is not None and note.winfo_exists():
            note.configure(text=text)
