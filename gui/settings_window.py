"""Окно настроек: тема, масштаб, история, трафик, обновление, «О программе», «Донат», лог."""

from __future__ import annotations

import os
import threading

import customtkinter as ctk

from core.config import APP_VERSION, DATA_DIR, app_root, load_config, save_config
from core.history import history_stats, load_history
from core.palette import THEMES, normalize_theme, theme_palette
from core.updater import check_update, run_update
from gui.history_window import show_history_window

STEP_KB = 500  # насколько менять лимит скорости кнопками +/-


class SettingsMixin:
    """Всё, что касается окна «Настройки»."""

    # --- открытие окна

    def open_settings(self) -> None:
        if self.settings_window is not None and self.settings_window.winfo_exists():
            self.render_settings()
            return

        palette = theme_palette(self.theme)
        window = ctk.CTkToplevel(self.root)
        window.title("Настройки")
        window.geometry(f"{self.s(430)}x{self.s(560)}")
        window.configure(background=palette["card"])
        self.settings_window = window
        self.render_settings()

    # --- содержимое окна

    def render_settings(self) -> None:
        window = self.settings_window
        if window is None or not window.winfo_exists():
            return
        palette = theme_palette(self.theme)
        window.configure(background=palette["card"])
        for widget in window.winfo_children():
            widget.destroy()

        cfg = load_config()

        ctk.CTkLabel(window, text="Настройки", font=self.font(16, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(12, 6))

        # --- тема
        ctk.CTkLabel(window, text="Тема", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(6, 2))
        theme_switch = ctk.CTkSegmentedButton(
            window, values=list(THEMES), command=self.set_theme,
            fg_color=palette["card"], unselected_color=palette["idle"],
            selected_color=palette["accent_light"], text_color=palette["text"],
            border_width=1,
        )
        theme_switch.set(normalize_theme(self.theme))
        theme_switch.pack(fill="x", padx=14, pady=(0, 6))
        ctk.CTkLabel(window, text="«Космос» — звёзды на фоне окна, «Барби» — розовая.",
                     font=self.font(10), text_color=palette["muted"]).pack(fill="x", padx=14)

        # --- масштаб
        ctk.CTkLabel(window, text="Масштаб интерфейса", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(8, 2))
        scale_slider = ctk.CTkSlider(window, from_=0.8, to=1.6, number_of_steps=16, command=self.set_scale,
                                     fg_color=palette["deep"], progress_color=palette["accent"],
                                     button_color=palette["accent"], button_hover_color=palette["accent_soft"])
        scale_slider.set(self.scale)
        scale_slider.pack(fill="x", padx=14, pady=(0, 2))
        self.scale_label = ctk.CTkLabel(window, text=f"{int(self.scale * 100)} %", font=self.font(11),
                                       text_color=palette["muted"])
        self.scale_label.pack(fill="x", padx=14)
        ctk.CTkLabel(window, text="Элементы и шрифты растут быстрее, чем окно.", font=self.font(10),
                     text_color=palette["muted"]).pack(fill="x", padx=14)

        # --- история скачиваний
        ctk.CTkLabel(window, text="История скачиваний", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(10, 2))
        self.history_check = ctk.CTkCheckBox(window, text="Сохранять журнал скачиваний", font=self.font(11),
                                            text_color=palette["text"])
        if cfg.get("history_enabled", True):
            self.history_check.select()
        self.history_check.pack(fill="x", padx=14)

        # --- показ логов и очередь
        ctk.CTkLabel(window, text="Показ работы", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(10, 2))
        self.logs_check = ctk.CTkCheckBox(window, text="Показывать логи в самом приложении",
                                         font=self.font(11), text_color=palette["text"],
                                         command=lambda: self.set_logs_mode(self.logs_check.get()))
        if cfg.get("show_logs", False):
            self.logs_check.select()
        self.logs_check.pack(fill="x", padx=14)
        ctk.CTkLabel(window, text="Если галочка снята — окно логов внизу не показывается, "
                                 "но лог всё равно пишется в data/log.txt.",
                     font=self.font(10), text_color=palette["muted"], justify="left",
                     wraplength=self.s(380)).pack(fill="x", padx=14)

        ctk.CTkLabel(window, text="Очередь ссылок", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(10, 2))
        self.queue_check = ctk.CTkCheckBox(window, text="Очередь: качать несколько ссылок сразу",
                                          font=self.font(11), text_color=palette["text"],
                                          command=lambda: self.set_queue_mode(self.queue_check.get()))
        if cfg.get("queue_enabled", False):
            self.queue_check.select()
        self.queue_check.pack(fill="x", padx=14)
        ctk.CTkLabel(window, text="Когда включено: появляется кнопка «＋ в очередь» и «⧕ Вставить несколько». "
                                 "Ссылки качаются одна за другой в лучшем качестве.",
                     font=self.font(10), text_color=palette["muted"], justify="left",
                     wraplength=self.s(380)).pack(fill="x", padx=14)

        limit_row = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["inner"])
        limit_row.pack(fill="x", padx=14, pady=(4, 4))
        self.history_limit_var = ctk.CTkEntry(limit_row, width=self.s(90), height=self.s(30),
                                             fg_color=palette["card"], border_color=palette["border"],
                                             text_color=palette["text"])
        self.history_limit_var.insert(0, str(int(cfg.get("history_limit", 200))))
        self.history_limit_var.pack(side="left", padx=8, pady=6)
        ctk.CTkLabel(limit_row, text="последних записей (0 — без лимита)", font=self.font(10),
                     text_color=palette["muted"]).pack(side="left")

        history_link = ctk.CTkLabel(window, text="📖 Открыть журнал скачиваний",
                                    font=("Segoe UI", max(9, int(11 * self.scale)), "underline"),
                                    text_color=palette["accent"], justify="left")
        history_link.bind("<Button-1>", lambda _event: show_history_window(self))
        history_link.pack(fill="x", padx=14)
        total, size = history_stats()
        ctk.CTkLabel(window, text=f"В журнале: {total} записей", font=self.font(10),
                     text_color=palette["muted"]).pack(fill="x", padx=14)

        # --- контроль входящего трафика
        ctk.CTkLabel(window, text="Контроль входящего трафика", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(10, 2))
        self.speed_check = ctk.CTkCheckBox(window, text="Ограничить скорость качания", font=self.font(11),
                                          text_color=palette["text"])
        if cfg.get("speed_limit_enabled", False):
            self.speed_check.select()
        self.speed_check.pack(fill="x", padx=14)

        speed_row = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["inner"])
        speed_row.pack(fill="x", padx=14, pady=(4, 4))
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
        ctk.CTkLabel(window, text="Если галочка снята — скорость не ограничивается никак.",
                     font=self.font(10), text_color=palette["muted"]).pack(fill="x", padx=14)

        # --- обновление с GitHub
        ctk.CTkLabel(window, text="Обновление", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(10, 2))
        repo_row = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["inner"])
        repo_row.pack(fill="x", padx=14, pady=(4, 4))
        self.repo_var = ctk.CTkEntry(repo_row, height=self.s(30), fg_color=palette["card"],
                                     border_color=palette["border"], text_color=palette["text"],
                                     placeholder_text="владелец/репозиторий (например, dimon/video-downloader)")
        self.repo_var.insert(0, cfg.get("github_repo", ""))
        self.repo_var.pack(side="left", fill="x", expand=True, padx=8, pady=6)

        update_row = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["inner"])
        update_row.pack(fill="x", padx=14, pady=(0, 4))
        ctk.CTkButton(update_row, text="Проверить", width=self.s(110), height=self.s(32), corner_radius=8,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"], text_color=palette["text"],
                      font=self.font(11), command=self.check_for_update).pack(side="left", padx=6, pady=6)
        ctk.CTkButton(update_row, text="Обновить", width=self.s(110), height=self.s(32), corner_radius=8,
                      fg_color=palette["accent"], hover_color=palette["accent_soft"], text_color="#ffffff",
                      font=self.font(11, True), command=self.do_update).pack(side="left", padx=6, pady=6)
        self.update_note = ctk.CTkLabel(window, text="Обновление скачивает только код (app.py, core, gui), "
                                                    "старая версия сохраняется в «Архив».",
                                        font=self.font(10), text_color=palette["muted"], justify="left")
        self.update_note.pack(fill="x", padx=14)

        # --- о программе и донат
        info_row = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["inner"])
        info_row.pack(fill="x", padx=14, pady=(8, 4))
        ctk.CTkButton(info_row, text="О программе", width=self.s(140), height=self.s(32), corner_radius=8,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"], text_color=palette["text"],
                      font=self.font(11), command=self.show_about).pack(side="left", padx=6, pady=6)
        ctk.CTkButton(info_row, text="Донат", width=self.s(110), height=self.s(32), corner_radius=8,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"], text_color=palette["text"],
                      font=self.font(11), command=self.show_donate).pack(side="left", padx=6, pady=6)
        donate_row = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["inner"])
        donate_row.pack(fill="x", padx=14, pady=(0, 4))
        self.donate_var = ctk.CTkEntry(donate_row, height=self.s(30), fg_color=palette["card"],
                                       border_color=palette["border"], text_color=palette["text"],
                                       placeholder_text="ссылка для доната (можно добавить позже)")
        self.donate_var.insert(0, cfg.get("donate_url", ""))
        self.donate_var.pack(side="left", fill="x", expand=True, padx=8, pady=6)

        # --- самая низ: ссылка на лог
        log_link = ctk.CTkLabel(window, text="📄 Открыть лог работы",
                                font=("Segoe UI", max(9, int(11 * self.scale)), "underline"),
                                text_color=palette["accent"], justify="left")
        log_link.bind("<Button-1>", lambda _event: self.open_log())
        log_link.pack(fill="x", padx=14, pady=(8, 10))
        self.log_link = log_link

        # Подгоняем окно под содержимое, чтобы низ не обрезался
        window.update_idletasks()
        screen_height = window.winfo_screenheight()
        needed = window.winfo_reqheight() + 24
        width = max(self.s(430), window.winfo_reqwidth() + 20)
        height = min(needed, int(screen_height * 0.92))
        window.geometry(f"{width}x{height}")
        window.resizable(True, needed > height)

    # --- службы

    def open_log(self) -> None:
        path = DATA_DIR / "log.txt"
        try:
            if not path.is_file():
                path.write_text("", encoding="utf-8")
            os.startfile(str(path))
        except Exception as exc:
            self.set_status(f"Не открыл лог: {exc}")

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
        if self.scale_label is not None and self.settings_window and self.settings_window.winfo_exists():
            self.scale_label.configure(text=f"{int(scale * 100)} %")
        self.rebuild_ui()

    def adjust_speed(self, delta: int) -> None:
        try:
            current = int(float(self.speed_var.get() or 0))
        except Exception:
            current = 0
        current = max(0, current + delta)
        self.speed_var.set(str(current))
        cfg = load_config()
        cfg["speed_limit_kb"] = current
        cfg["speed_limit_enabled"] = bool(self.speed_check.get())
        save_config(cfg)
        self.set_status(f"Лимит скорости: {current} КБ/с" if cfg["speed_limit_enabled"] else "Ограничение скорости выключено")

    def set_logs_mode(self, value) -> None:
        self.show_logs = bool(value)
        cfg = load_config()
        cfg["show_logs"] = self.show_logs
        save_config(cfg)
        self.rebuild_ui()
        self.set_status("Логи показаны в окне" if self.show_logs else "Логи в окне скрыты (файл log.txt продолжает писаться)")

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
        cfg["history_enabled"] = bool(self.history_check.get())
        try:
            cfg["history_limit"] = max(0, int(float(self.history_limit_var.get() or 0)))
        except Exception:
            cfg["history_limit"] = 200
        cfg["speed_limit_enabled"] = bool(self.speed_check.get())
        try:
            cfg["speed_limit_kb"] = max(0, int(float(self.speed_var.get() or 0)))
        except Exception:
            cfg["speed_limit_kb"] = 0
        cfg["github_repo"] = self.repo_var.get().strip()
        cfg["donate_url"] = self.donate_var.get().strip()
        cfg["show_logs"] = bool(getattr(self, "logs_check", None) and self.logs_check.get())
        cfg["queue_enabled"] = bool(getattr(self, "queue_check", None) and self.queue_check.get())
        save_config(cfg)
        return cfg

    def check_for_update(self) -> None:
        cfg = self.save_settings()
        repo = cfg.get("github_repo", "")
        self.update_note.configure(text="Проверяю обновление на GitHub…")

        def worker() -> None:
            try:
                is_new, remote, message = check_update(repo)
            except Exception as exc:
                message = f"Проверить обновление не удалось: {exc}"
                remote = ""
            self.jobs.put(("note", message))

        threading.Thread(target=worker, daemon=True).start()

    def do_update(self) -> None:
        cfg = self.save_settings()
        repo = cfg.get("github_repo", "")
        if not repo:
            self.set_status("Сначала укажи репозиторий GitHub в поле «Обновление»")
            return
        self.update_note.configure(text="Скачиваю обновление…")

        def worker() -> None:
            try:
                ok, message = run_update(repo, app_root())
            except Exception as exc:
                ok, message = False, f"Обновление не прошло: {exc}"
            self.jobs.put(("note", message))
            self.jobs.put(("status", message))

        threading.Thread(target=worker, daemon=True).start()

    def show_about(self) -> None:
        palette = theme_palette(self.theme)
        window = ctk.CTkToplevel(self.root)
        window.title("О программе")
        window.geometry(f"{self.s(420)}x{self.s(320)}")
        self.about_window = window
        window.configure(background=palette["card"])
        text = (
            f"Видеоскачиватель, версия {APP_VERSION} — простая программа, которая качает "
            "видео с сайтов (VK, YouTube, Rutube, OK и других).\n\n"
            "1. Вставь ссылку и нажми «Проверить».\n"
            "2. Выбери качество — программа сразу показывает, сколько это байт.\n"
            "3. Нажми «Скачать». Зелёная полоса показывает, сколько уже готово.\n\n"
            "Видео и звук качаются отдельно, программа склеивает их сама. "
            "Готовые файлы лежат в папке «Скачанное» (или в той, которую ты выбрал). "
            "Разные разрешения одного видео — разные файлы, они не затирают друг друга.\n\n"
            "Если включить «Очередь» в настройках, можно добавить сразу несколько ссылок: "
            "они будут качаться одна за другой в лучшем качестве.\n\n"
            "Настройки, журнал скачиваний и лог работы — в папке data рядом с программой."
        )
        ctk.CTkLabel(window, text="О программе", font=self.font(16, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(12, 6))
        about_label = ctk.CTkLabel(window, text=text, font=self.font(11), text_color=palette["text"],
                                   justify="left", wraplength=self.s(380))
        about_label.pack(fill="x", padx=14, pady=(0, 10))
        self.about_label = about_label

    def show_donate(self) -> None:
        palette = theme_palette(self.theme)
        cfg = load_config()
        url = cfg.get("donate_url", "").strip()
        window = ctk.CTkToplevel(self.root)
        window.title("Донат")
        window.geometry(f"{self.s(400)}x{self.s(220)}")
        window.configure(background=palette["card"])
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
