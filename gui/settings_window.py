"""Окно настроек с разделами (табами): внешний вид, история, очередь, показ работы,
трафик, обновление, установка, «О программе»."""

from __future__ import annotations

import os
import threading

import customtkinter as ctk

from core.config import APP_VERSION, DATA_DIR, GITHUB_URL, app_root, load_config, save_config
from core.history import history_stats
from core.installer import default_install_dir, display_install_path, is_installed, system_requirements
from core.palette import THEMES, normalize_theme, theme_palette
from core.updater import check_update, github_url, repo_from_config, run_update
from gui.dialogs import fit_to_content, make_dialog
from gui.history_window import show_history_window

STEP_KB = 500  # насколько менять лимит скорости кнопками +/-

SECTIONS = (
    "Внешний вид",
    "История",
    "Очередь",
    "Показ работы",
    "Трафик",
    "Обновление",
    "Установка",
    "О программе",
)


class SettingsMixin:
    """Всё, что касается окна «Настройки» (раздел choice хранится в self.settings_section)."""

    # --- открытие окна

    def open_settings(self) -> None:
        if self.settings_window is not None and self.settings_window.winfo_exists():
            self.render_settings()
            return

        window = make_dialog(self, "Настройки", self.s(460), self.s(520))
        self.settings_window = window
        self.render_settings()

    # --- бар разделов

    def render_settings(self) -> None:
        window = self.settings_window
        if window is None or not window.winfo_exists():
            return
        palette = theme_palette(self.theme)
        window.configure(background=palette["card"])
        for widget in window.winfo_children():
            widget.destroy()

        if not getattr(self, "settings_section", None):
            self.settings_section = SECTIONS[0]

        ctk.CTkLabel(window, text="Настройки", font=self.font(16, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(12, 4))

        self.section_bar = ctk.CTkSegmentedButton(
            window, values=list(SECTIONS), command=self.set_section,
            fg_color=palette["deep"], unselected_color=palette["idle"],
            selected_color=palette["accent_light"], text_color=palette["text"],
            border_width=1,
        )
        self.section_bar.set(self.settings_section)
        self.section_bar.pack(fill="x", padx=14, pady=(0, 8))

        self.section_content = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["inner"])
        self.section_content.pack(fill="both", expand=True, padx=14, pady=(0, 12))

        self.render_section(self.settings_section)
        fit_to_content(self, window, self.s(430))

    def set_section(self, name: str) -> None:
        self.settings_section = name
        self.render_section(name)

    def render_section(self, name: str) -> None:
        """Уничтожает содержимое ниже бара и рисует только выбранный раздел."""
        content = getattr(self, "section_content", None)
        if content is None or not content.winfo_exists():
            return
        for widget in content.winfo_children():
            widget.destroy()

        cfg = load_config()
        palette = theme_palette(self.theme)
        builder = {
            "Внешний вид": self._render_appearance,
            "История": self._render_history,
            "Очередь": self._render_queue,
            "Показ работы": self._render_logs,
            "Трафик": self._render_traffic,
            "Обновление": self._render_update,
            "Установка": self._render_install,
            "О программе": self._render_about_section,
        }.get(name)
        if builder is not None:
            builder(cfg, palette, content)

    # --- раздел «Внешний вид»

    def _render_appearance(self, cfg, palette, content) -> None:
        ctk.CTkLabel(content, text="Тема", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=10, pady=(8, 2))
        theme_switch = ctk.CTkSegmentedButton(
            content, values=list(THEMES), command=self.set_theme,
            fg_color=palette["card"], unselected_color=palette["idle"],
            selected_color=palette["accent_light"], text_color=palette["text"],
            border_width=1,
        )
        theme_switch.set(normalize_theme(self.theme))
        theme_switch.pack(fill="x", padx=10, pady=(0, 4))
        ctk.CTkLabel(content, text="«Космос» — звёзды на фоне окна, «Барби» — розовая.",
                     font=self.font(10), text_color=palette["muted"]).pack(fill="x", padx=10)

        ctk.CTkLabel(content, text="Масштаб интерфейса", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=10, pady=(10, 2))
        scale_slider = ctk.CTkSlider(content, from_=0.8, to=1.6, number_of_steps=16, command=self.set_scale,
                                     fg_color=palette["deep"], progress_color=palette["accent"],
                                     button_color=palette["accent"], button_hover_color=palette["accent_soft"])
        scale_slider.set(self.scale)
        scale_slider.pack(fill="x", padx=10, pady=(0, 2))
        self.scale_label = ctk.CTkLabel(content, text=f"{int(self.scale * 100)} %", font=self.font(11),
                                       text_color=palette["muted"])
        self.scale_label.pack(fill="x", padx=10)
        ctk.CTkLabel(content, text="Элементы и шрифты растут быстрее, чем окно.", font=self.font(10),
                     text_color=palette["muted"]).pack(fill="x", padx=10)

    # --- раздел «История»

    def _render_history(self, cfg, palette, content) -> None:
        self.history_check = ctk.CTkCheckBox(content, text="Вести историю скачиваний", font=self.font(11),
                                            text_color=palette["text"])
        if cfg.get("history_enabled", True):
            self.history_check.select()
        self.history_check.pack(fill="x", padx=10, pady=(8, 4))

        limit_row = ctk.CTkFrame(content, corner_radius=8, fg_color=palette["card"])
        limit_row.pack(fill="x", padx=10, pady=(2, 4))
        ctk.CTkLabel(limit_row, text="Сколько хранить последних", font=self.font(10),
                     text_color=palette["muted"]).pack(side="left", padx=8)
        self.history_limit_var = ctk.CTkEntry(limit_row, width=self.s(90), height=self.s(30),
                                             fg_color=palette["card"], border_color=palette["border"],
                                             text_color=palette["text"])
        self.history_limit_var.insert(0, str(int(cfg.get("history_limit", 200))))
        self.history_limit_var.pack(side="left", padx=8, pady=6)
        ctk.CTkLabel(limit_row, text="записей (0 — без лимита)", font=self.font(10),
                     text_color=palette["muted"]).pack(side="left")

        ctk.CTkButton(content, text="Открыть журнал", width=self.s(160), height=self.s(32), corner_radius=8,
                      fg_color=palette["accent"], hover_color=palette["accent_soft"], text_color="#ffffff",
                      font=self.font(11, True), command=self.open_log_window).pack(fill="x", padx=10, pady=(4, 4))
        total, _size = history_stats()
        ctk.CTkLabel(content, text=f"В журнале: {total} записей", font=self.font(10),
                     text_color=palette["muted"]).pack(fill="x", padx=10)

    def open_log_window(self) -> None:
        show_history_window(self)

    # --- раздел «Очередь»

    def _render_queue(self, cfg, palette, content) -> None:
        self.queue_check = ctk.CTkCheckBox(content, text="Очередь: качать несколько ссылок сразу",
                                          font=self.font(11), text_color=palette["text"],
                                          command=lambda: self.set_queue_mode(self.queue_check.get()))
        if cfg.get("queue_enabled", False):
            self.queue_check.select()
        self.queue_check.pack(fill="x", padx=10, pady=(8, 4))
        ctk.CTkLabel(content, text="Когда включено: появляется кнопка «＋ в очередь» и «⧕ Вставить несколько». "
                                   "Ссылки качаются одна за другой в лучшем качестве.",
                     font=self.font(10), text_color=palette["muted"], justify="left",
                     wraplength=self.s(380)).pack(fill="x", padx=10)
    # --- раздел «Показ работы»

    def _render_logs(self, cfg, palette, content) -> None:
        self.logs_check = ctk.CTkCheckBox(content, text="Показывать логи в самом приложении",
                                         font=self.font(11), text_color=palette["text"],
                                         command=lambda: self.set_logs_mode(self.logs_check.get()))
        if cfg.get("show_logs", False):
            self.logs_check.select()
        self.logs_check.pack(fill="x", padx=10, pady=(8, 4))
        ctk.CTkLabel(content, text="Если галочка снята — окно логов внизу не показывается, "
                                   "но лог всё равно пишется в data/log.txt.",
                     font=self.font(10), text_color=palette["muted"], justify="left",
                     wraplength=self.s(380)).pack(fill="x", padx=10)

        log_link = ctk.CTkLabel(content, text="📄 Открыть лог работы",
                                font=("Segoe UI", max(9, int(11 * self.scale)), "underline"),
                                text_color=palette["accent"], justify="left")
        log_link.bind("<Button-1>", lambda _event: self.open_log())
        log_link.pack(fill="x", padx=10, pady=(8, 4))
        self.log_link = log_link

    # --- раздел «Трафик»

    def _render_traffic(self, cfg, palette, content) -> None:
        self.speed_check = ctk.CTkCheckBox(content, text="Ограничить скорость качания", font=self.font(11),
                                          text_color=palette["text"])
        if cfg.get("speed_limit_enabled", False):
            self.speed_check.select()
        self.speed_check.pack(fill="x", padx=10, pady=(8, 4))

        speed_row = ctk.CTkFrame(content, corner_radius=8, fg_color=palette["card"])
        speed_row.pack(fill="x", padx=10, pady=(4, 4))
        minus = ctk.CTkButton(speed_row, text="−", width=self.s(34), height=self.s(30), corner_radius=8,
                              fg_color=palette["idle"], hover_color=palette["accent_soft"],
                              text_color=palette["text"], font=self.font(12, True),
                              command=lambda: self.adjust_speed(-STEP_KB))
        minus.pack(side="left", padx=6, pady=6)
        self.speed_var = ctk.CTkEntry(speed_row, width=self.s(90), height=self.s(30),
                                      fg_color=palette["card"], border_color=palette["border"],
                                      text_color=palette["text"])
        self.speed_var.insert(0, str(int(cfg.get("speed_limit_kb", 2000))))
        self.speed_var.pack(side="left", padx=4, pady=6)
        ctk.CTkLabel(speed_row, text="КБ/с", font=self.font(10), text_color=palette["muted"]).pack(side="left", padx=4)
        plus = ctk.CTkButton(speed_row, text="+", width=self.s(34), height=self.s(30), corner_radius=8,
                             fg_color=palette["idle"], hover_color=palette["accent_soft"],
                             text_color=palette["text"], font=self.font(12, True),
                             command=lambda: self.adjust_speed(STEP_KB))
        plus.pack(side="right", padx=6, pady=6)
        ctk.CTkLabel(content, text="Шаг кнопок — 500 КБ/с. Если галочка снята — скорость не ограничивается никак.",
                     font=self.font(10), text_color=palette["muted"], justify="left",
                     wraplength=self.s(380)).pack(fill="x", padx=10)
    # --- раздел «Обновление»

    def _render_update(self, cfg, palette, content) -> None:
        head = ctk.CTkFrame(content, corner_radius=8, fg_color=palette["card"])
        head.pack(fill="x", padx=10, pady=(8, 4))
        ctk.CTkLabel(head, text="Релизы: " + GITHUB_URL, font=self.font(10),
                     text_color=palette["muted"], justify="left", wraplength=self.s(400)).pack(fill="x", padx=10, pady=(6, 2))

        update_row = ctk.CTkFrame(content, corner_radius=8, fg_color=palette["card"])
        update_row.pack(fill="x", padx=10, pady=(0, 4))
        ctk.CTkButton(update_row, text="Проверить", width=self.s(110), height=self.s(32), corner_radius=8,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"], text_color=palette["text"],
                      font=self.font(11), command=self.check_for_update).pack(side="left", padx=6, pady=6)
        ctk.CTkButton(update_row, text="Обновить", width=self.s(110), height=self.s(32), corner_radius=8,
                      fg_color=palette["accent"], hover_color=palette["accent_soft"], text_color="#ffffff",
                      font=self.font(11, True), command=self.do_update).pack(side="left", padx=6, pady=6)
        self.update_note = ctk.CTkLabel(content, text="Сравнивается версия в программе и версия на GitHub. "
                                                     "Если на GitHub новее — обновляемся, иначе версия актуальная. "
                                                     "Старая копия сохраняется в «Архив».",
                                         font=self.font(10), text_color=palette["muted"], justify="left",
                                         wraplength=self.s(400))
        self.update_note.pack(fill="x", padx=10)

    # --- раздел «Установка»

    def _render_install(self, cfg, palette, content) -> None:
        row = ctk.CTkFrame(content, corner_radius=8, fg_color=palette["card"])
        row.pack(fill="x", padx=10, pady=(8, 4))
        ctk.CTkLabel(row, text="Папка установки", font=self.font(11, True),
                     text_color=palette["text"]).pack(fill="x", padx=10, pady=(8, 2))
        default = cfg.get("install_dir") or str(default_install_dir())
        self.install_path_entry = ctk.CTkEntry(row, width=self.s(300), height=self.s(32))
        self.install_path_entry.insert(0, default)
        self.install_path_entry.pack(fill="x", padx=10)
        self.install_hint = ctk.CTkLabel(row, text="", font=self.font(10),
                                         text_color=palette["muted"], justify="left", wraplength=self.s(400))
        self.install_hint.pack(fill="x", padx=10, pady=(2, 4))

        def refresh_hint() -> None:
            try:
                shown = display_install_path(self.install_path_entry.get())
            except Exception:
                shown = ""
            self.install_hint.configure(text=f"Файлы и видео будут здесь: {shown}")

        def browse() -> None:
            try:
                from tkinter import filedialog

                start = self.install_path_entry.get() or str(default_install_dir())
                chosen = filedialog.askdirectory(initialdir=start, title="Выбрать папку установки")
                if chosen:
                    self.install_path_entry.delete(0, "end")
                    self.install_path_entry.insert(0, chosen)
            except Exception as exc:
                self.set_status(f"Не удалось открыть проводник: {exc}")
            refresh_hint()

        refresh_hint()
        self.install_path_entry.bind("<KeyRelease>", lambda _=None: refresh_hint())

        ctk.CTkButton(row, text="Обзор…", width=self.s(90), height=self.s(32), corner_radius=8,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"], text_color=palette["text"],
                      font=self.font(10), command=browse).pack(side="left", padx=6, pady=6)
        ctk.CTkButton(row, text="Установить сюда", width=self.s(150), height=self.s(32), corner_radius=8,
                      fg_color=palette["accent"], hover_color=palette["accent_soft"], text_color="#ffffff",
                      font=self.font(11, True), command=self.install_here).pack(side="left", padx=6, pady=6)
        ctk.CTkButton(row, text="Удалить установку", width=self.s(150), height=self.s(32), corner_radius=8,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"], text_color=palette["text"],
                      font=self.font(11), command=self.do_uninstall).pack(side="left", padx=6, pady=6)

        path = cfg.get("install_dir") or ""
        status = "установлено" if is_installed() else "портабльная версия — устанавливать не нужно"
        ctk.CTkLabel(content, text=f"Сейчас: {status}", font=self.font(10),
                     text_color=palette["muted"], justify="left", wraplength=self.s(560)).pack(fill="x", padx=10, pady=(6, 0))
        ctk.CTkLabel(content, text="Установка копирует программу в выбранную папку: `data\\`, `Скачанное\\`, "
                               "`Uninstall.bat` и ярлык. Удаление убирает только папку установки и ярлыки, "
                               "которые в неё ведут — другие программы не трогает.",
                     font=self.font(10), text_color=palette["muted"], justify="left",
                     wraplength=self.s(400)).pack(fill="x", padx=10)
        ctk.CTkLabel(content, text=self._requirements_text(), font=self.font(10),
                     text_color=palette["muted"], justify="left", wraplength=self.s(400)).pack(fill="x", padx=10, pady=(8, 4))

    @staticmethod
    def _requirements_text() -> str:
        """Блок требований: свои пункты + подробности из core.installer."""
        lines = [
            "Требования к системе",
            "- Windows 10 или 11 (64-бит).",
            "- Python 3.12+ — нужен только для запуска из исходников (exe работает сам).",
            "- Около 1 ГБ свободной памяти.",
            "- ffmpeg — приложение само скачивает и использует встроенный.",
            "- Интернет для проверки ссылки и скачивания.",
        ]
        extra = system_requirements()
        if isinstance(extra, str):
            for line in extra.splitlines()[1:]:
                if "диске" in line or "Оперативной" in line or "Антивирус" in line or "Defender" in line:
                    lines.append(line)
        return "\n".join(lines)
    # --- раздел «О программе»

    def _render_about_section(self, cfg, palette, content) -> None:
        row = ctk.CTkFrame(content, corner_radius=8, fg_color=palette["card"])
        row.pack(fill="x", padx=10, pady=(8, 4))
        ctk.CTkButton(row, text="О программе", width=self.s(140), height=self.s(32), corner_radius=8,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"], text_color=palette["text"],
                      font=self.font(11), command=self.show_about).pack(side="left", padx=6, pady=6)
        ctk.CTkButton(row, text="Донат", width=self.s(110), height=self.s(32), corner_radius=8,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"], text_color=palette["text"],
                      font=self.font(11), command=self.show_donate).pack(side="left", padx=6, pady=6)
        ctk.CTkButton(row, text="GitHub", width=self.s(110), height=self.s(32), corner_radius=8,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"], text_color=palette["text"],
                      font=self.font(11), command=self.open_github).pack(side="left", padx=6, pady=6)

        donate_row = ctk.CTkFrame(content, corner_radius=8, fg_color=palette["card"])
        donate_row.pack(fill="x", padx=10, pady=(0, 6))
        self.donate_var = ctk.CTkEntry(donate_row, height=self.s(30), fg_color=palette["card"],
                                       border_color=palette["border"], text_color=palette["text"],
                                       placeholder_text="ссылка для доната (можно добавить позже)")
        self.donate_var.insert(0, cfg.get("donate_url", ""))
        self.donate_var.pack(side="left", fill="x", expand=True, padx=8, pady=6)

        ctk.CTkLabel(content, text=self._requirements_text(), font=self.font(10),
                     text_color=palette["muted"], justify="left", wraplength=self.s(400)).pack(fill="x", padx=10)
        ctk.CTkLabel(content, text=f"Версия {APP_VERSION}. Данные: {DATA_DIR}", font=self.font(10),
                     text_color=palette["muted"], justify="left", wraplength=self.s(400)).pack(fill="x", padx=10)
        ctk.CTkLabel(content, text="Релизы и исходный код: " + github_url(), font=self.font(10),
                     text_color=palette["muted"], justify="left", wraplength=self.s(400)).pack(fill="x", padx=10)

    # --- службы

    def open_github(self) -> None:
        """Открывает страницу релизов в браузере."""
        url = github_url()
        try:
            os.startfile(url)
            self.set_status(f"Открыл репозиторий: {url}")
        except Exception as exc:
            self.set_status(f"Не открыл ссылку: {exc}")

    def open_log(self) -> None:
        path = DATA_DIR / "log.txt"
        try:
            if not path.is_file():
                path.write_text("", encoding="utf-8")
            os.startfile(str(path))
        except Exception as exc:
            self.set_status(f"Не открыл лог: {exc}")

    @staticmethod
    def _alive(widget) -> bool:
        return widget is not None and widget.winfo_exists()

    def set_theme(self, name: str) -> None:
        name = normalize_theme(name)
        if name == self.theme:
            return
        self.theme = name
        cfg = load_config()
        cfg["theme"] = name
        save_config(cfg)
        self.rebuild_ui()

    def set_scale(self, value) -> None:
        scale = round(float(value), 2)
        if abs(scale - self.scale) < 0.01:
            return
        self.scale = scale
        cfg = load_config()
        cfg["scale"] = scale
        save_config(cfg)
        if self._alive(getattr(self, "scale_label", None)):
            self.scale_label.configure(text=f"{int(scale * 100)} %")
        self.rebuild_ui()
    def adjust_speed(self, delta: int) -> None:
        try:
            current = int(float(self.speed_var.get() or 0))
        except Exception:
            current = 0
        current = max(0, current + delta)
        if self._alive(getattr(self, "speed_var", None)):
            self.speed_var.set(str(current))
        cfg = load_config()
        cfg["speed_limit_kb"] = current
        cfg["speed_limit_enabled"] = bool(getattr(self, "speed_check", None) and self.speed_check.get())
        save_config(cfg)
        self.set_status(f"Лимит скорости: {current} КБ/с" if cfg["speed_limit_enabled"]
                        else "Ограничение скорости выключено")

    def set_logs_mode(self, value) -> None:
        self.show_logs = bool(value)
        cfg = load_config()
        cfg["show_logs"] = self.show_logs
        save_config(cfg)
        self.rebuild_ui()
        self.set_status("Логи показаны в окне" if self.show_logs
                        else "Логи в окне скрыты (файл log.txt продолжает писаться)")

    def set_queue_mode(self, value) -> None:
        self.queue_enabled = bool(value)
        cfg = load_config()
        cfg["queue_enabled"] = self.queue_enabled
        save_config(cfg)
        if not self.queue_enabled:
            self.queue_active = False
        self.rebuild_ui()
        self.set_status("Очередь ссылок включена: нажимай «＋ в очередь»" if self.queue_enabled
                        else "Очередь ссылок выключена")

    def save_settings(self) -> None:
        cfg = load_config()
        if self._alive(getattr(self, "history_check", None)):
            cfg["history_enabled"] = bool(self.history_check.get())
        if self._alive(getattr(self, "history_limit_var", None)):
            try:
                cfg["history_limit"] = max(0, int(float(self.history_limit_var.get() or 0)))
            except Exception:
                cfg["history_limit"] = 200
        if self._alive(getattr(self, "speed_check", None)):
            cfg["speed_limit_enabled"] = bool(self.speed_check.get())
        if self._alive(getattr(self, "speed_var", None)):
            try:
                cfg["speed_limit_kb"] = max(0, int(float(self.speed_var.get() or 0)))
            except Exception:
                cfg["speed_limit_kb"] = 0
        if self._alive(getattr(self, "donate_var", None)):
            cfg["donate_url"] = self.donate_var.get().strip()
        if self._alive(getattr(self, "logs_check", None)):
            cfg["show_logs"] = bool(self.logs_check.get())
        if self._alive(getattr(self, "queue_check", None)):
            cfg["queue_enabled"] = bool(self.queue_check.get())
        save_config(cfg)
        return cfg
    def check_for_update(self) -> None:
        self.save_settings()
        repo = repo_from_config()
        if self._alive(getattr(self, "update_note", None)):
            self.update_note.configure(text="Проверяю обновление на GitHub…")
        else:
            self.set_status("Проверяю обновление на GitHub…")

        def worker() -> None:
            try:
                _is_new, _remote, message = check_update(repo)
            except Exception as exc:
                message = f"Проверить обновление не удалось: {exc}"
            self.jobs.put(("note", message))

        threading.Thread(target=worker, daemon=True).start()

    def do_update(self) -> None:
        self.save_settings()
        repo = repo_from_config()
        if self._alive(getattr(self, "update_note", None)):
            self.update_note.configure(text="Скачиваю обновление…")
        else:
            self.set_status("Скачиваю обновление…")

        def worker() -> None:
            try:
                _ok, message = run_update(repo, app_root())
            except Exception as exc:
                message = f"Обновление не прошло: {exc}"
            self.jobs.put(("note", message))
            self.jobs.put(("status", message))

        threading.Thread(target=worker, daemon=True).start()

    def show_about(self) -> None:
        palette = theme_palette(self.theme)
        window = make_dialog(self, "О программе", self.s(420), self.s(340))
        self.about_window = window
        text = (
            f"Видеоскачиватель, версия {APP_VERSION} — простая программа, которая качает "
            "видео с сайтов (VK, YouTube, Rutube, OK и других).\n\n"
            "1. Вставь ссылку и нажми «Проверить».\n"
            "2. Выбери качество — программа сразу показывает, сколько это байт.\n"
            "3. Нажми «Скачать». Зелёная полоса показывает, сколько уже готово.\n\n"
            "Видео и звук качаются отдельно, программа склеивает их сама. "
            "Готовые файлы лежат в папке «Скачанное» (или в той, которую ты выбрал).\n\n"
            "Если включить «Очередь» в настройках, можно добавить сразу несколько ссылок: "
            "они будут качаться одна за другой в лучшем качестве.\n\n"
            "Настройки, журнал скачиваний и лог работы — в папке data рядом с программой."
        )
        ctk.CTkLabel(window, text="О программе", font=self.font(16, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(12, 6))
        about_label = ctk.CTkLabel(window, text=text, font=self.font(11), text_color=palette["text"],
                                   justify="left", wraplength=self.s(380))
        about_label.pack(fill="x", padx=14, pady=(0, 6))
        self.about_label = about_label
        ctk.CTkLabel(window, text=self._requirements_text(), font=self.font(10),
                     text_color=palette["muted"], justify="left", wraplength=self.s(380)).pack(fill="x", padx=14)

        url = github_url()
        link = ctk.CTkLabel(window, text="Релизы и исходный код: " + url,
                            font=("Segoe UI", max(9, int(11 * self.scale)), "underline"),
                            text_color=palette["accent"], justify="left", wraplength=self.s(380))
        link.pack(fill="x", padx=14, pady=(6, 4))
        self.github_link = link
        link.bind("<Button-1>", lambda _event: self.open_github())
        ctk.CTkLabel(window, text="Нажми на ссылку — откроется страница с релизами.",
                     font=self.font(10), text_color=palette["muted"], justify="left",
                     wraplength=self.s(380)).pack(fill="x", padx=14)
        fit_to_content(self, window, self.s(420))
    def show_donate(self) -> None:
        palette = theme_palette(self.theme)
        cfg = load_config()
        url = cfg.get("donate_url", "").strip()
        window = make_dialog(self, "Донат", self.s(400), self.s(220))
        ctk.CTkLabel(window, text="Поддержать разработчика", font=self.font(16, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(12, 6))
        if url:
            ctk.CTkLabel(window, text=url, font=("Segoe UI", max(9, int(11 * self.scale)), "underline"),
                         text_color=palette["accent"], justify="left").pack(fill="x", padx=14)
            ctk.CTkLabel(window, text="Нажми на ссылку — откроется страница оплаты.",
                         font=self.font(10), text_color=palette["muted"]).pack(fill="x", padx=14)

            def open_link() -> None:
                try:
                    os.startfile(url)
                except Exception as exc:
                    self.set_status(f"Не открыл ссылку: {exc}")

            window.bind("<Button-1>", lambda _event: open_link())
        else:
            ctk.CTkLabel(window, text="Ссылки для доната пока нет — разработчик добавит её позже "
                                     "в поле «Донат» в настройках.", font=self.font(11),
                         text_color=palette["muted"], justify="left", wraplength=self.s(360)).pack(fill="x", padx=14)
        fit_to_content(self, window, self.s(400))

    def rebuild_ui(self) -> None:
        state = {
            "url": self.url_var.get(),
            "out": self.out_var.get(),
            "cookies": self.cookies_var.get(),
            "audio": bool(self.audio_only.get()),
            "playlist": bool(self.all_playlist.get()),
            "status": self.status_label.cget("text"),
            "progress": getattr(self, "progress_value", 0.0),
            "ready": getattr(self, "ready_value", 0.0),
            "file_text": self.speed_label.cget("text") if getattr(self, "speed_label", None) else "",
            "log": self.log_box.get("1.0", "end") if getattr(self, "log_box", None) else "",
        }
        for widget in self.root.winfo_children():
            if isinstance(widget, ctk.CTkToplevel):
                continue  # окно настроек живёт отдельно
            widget.destroy()
        self.stars = []
        self.comet = None
        self.thumb_image = None
        self.option_buttons = []
        self.build_ui()

        self.url_var.set(state["url"])
        self.out_var.set(state["out"])
        self.cookies_var.set(state["cookies"])
        if state["audio"]:
            self.audio_only.select()
        if state["playlist"]:
            self.all_playlist.select()
        if state["file_text"]:
            self.speed_label.configure(text=state["file_text"])
        self.ready_bar.set(state["ready"])
        if state["log"] and self.log_box is not None:
            self.log_box.insert("end", state["log"])
            self.log_box.see("end")
        self.status_label.configure(text=state["status"])

        if self.preview:
            self.show_preview(self.preview, reuse_thumb=True)
        else:
            self.render_options()

        if getattr(self, "queue_active", False) and self.queue:
            self.render_queue()
            self.preview_view.pack_forget()
            self.queue_view.pack(fill="both", expand=True)

        if self.settings_window is not None and self.settings_window.winfo_exists():
            self.render_settings()
