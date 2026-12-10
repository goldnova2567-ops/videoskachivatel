"""Основное окно: проверка ссылки, превью, выбор качества, скачивание, индикатор готовности."""

from __future__ import annotations

import os
import queue
import sys
import threading
import time
import traceback
from pathlib import Path

import customtkinter as ctk

from core.config import (APP_NAME, COOKIE_SOURCES, QUALITY_FORMATS, append_log, app_root,
                         default_out_dir, ffmpeg_report, find_ffmpeg, load_config, save_config)
from core.brand import logo_image, apply_window_icon
from core.downloader import Downloader
from core.history import add_record
from core.legal import is_accepted
from core.palette import DEFAULT_THEME, theme_palette
from core.probe import load_thumbnail, probe, quality_options
from core.utils import friendly_error, human_duration, human_size
from gui.dialogs import set_titlebar_color
from gui.cookies_help import CookiesMixin, describe_browsers
from gui.install_dialog import InstallMixin
from gui.legal import legal_hint, show_legal_dialog
from gui.queue_view import QueueMixin
from gui.settings_window import SettingsMixin
from gui.widgets import CosmosMixin, StyleMixin


def _active_probe():
    """Функция probe из модуля app (если её подменили тесты) — иначе обычная probe из core.probe.

    Так gui_final_test может заменить app.probe на «висящую» и проверить watchdog.
    """
    for name in ("app", "__main__"):
        candidate = getattr(sys.modules.get(name), "probe", None)
        if callable(candidate):
            return candidate
    return probe


class App(InstallMixin, SettingsMixin, StyleMixin, CosmosMixin, QueueMixin, CookiesMixin):
    def __init__(self) -> None:
        from tkinter import filedialog

        self.filedialog = filedialog

        ctk.set_default_color_theme("blue")

        cfg = load_config()
        self.theme = cfg.get("theme", DEFAULT_THEME)
        self.scale = float(cfg.get("scale", 1.0))
        self.show_logs = bool(cfg.get("show_logs", False))
        self.queue_enabled = bool(cfg.get("queue_enabled", False))
        self.ffmpeg = find_ffmpeg()
        append_log(ffmpeg_report())

        self.jobs: queue.Queue = queue.Queue()
        self.downloader: Downloader | None = None
        self.preview: dict | None = None
        self.options: list[dict] = []
        self.selected: dict | None = None
        self.thumb_image = None
        self.thumb_path: Path | None = None
        self.option_buttons: list = []
        self.stars: list = []
        self.comet = None
        self.progress_value = 0.0
        self.ready_value = 0.0
        self.scale_label = None
        self.settings_window = None
        self.legal_window = None
        self.check_token = 0
        self.check_cancel = threading.Event()
        self.queue_list = None
        self.init_queue()

        self.root = ctk.CTk()
        self.root.title(APP_NAME)
        apply_window_icon(self.root)  # значок логотипа в заголовке окна

        self.build_ui()
        # Установка — отдельная программа (установщик). Сама portable-версия
        # ни о чём не спрашивает: она работает там, где лежит.
        self.root.after(200, self.poll_jobs)
        self.root.after(900, self.twinkle)  # внутри есть проверка, нужны ли звёзды
        # Правовая информация: при первом запуске показываем условия и ждём согласия.
        self.root.after(600, self.ensure_legal_notice)

    # --- сборка окна

    def build_ui(self) -> None:
        palette = theme_palette(self.theme)
        mode = palette.get("mode", "dark")
        if str(ctk.get_appearance_mode()).lower() != mode:
            ctk.set_appearance_mode(mode)
        set_titlebar_color(self.root, mode == "dark")
        self.root.configure(background=palette["bg"])
        margin = palette["margin"]
        gap = palette["gap"]
        btn_text = palette["button_text"]

        # фон со звёздами рисуется первым — всё остальное ляжет поверх него
        import tkinter as tk

        self.bg_canvas = tk.Canvas(self.root, bg=palette["bg"], highlightthickness=0)
        self.bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        if palette["stars"]:
            self.draw_stars()

        # шапка
        header = ctk.CTkFrame(self.root, corner_radius=14, height=self.s(64), fg_color=palette["card"])
        header.pack(fill="x", padx=self.s(margin), pady=(self.s(14), self.s(8)))
        header.pack_propagate(False)
        ctk.CTkButton(header, text="⚙ Настройки", width=self.s(120), height=self.s(34), corner_radius=8,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"], text_color=btn_text,
                      font=self.font(11), command=self.open_settings).pack(side="right", padx=self.s(10))
        self.legal_btn = ctk.CTkButton(header, text="⚖ Права", width=self.s(90), height=self.s(34),
                                       corner_radius=8, fg_color=palette["idle"],
                                       hover_color=palette["accent_soft"], text_color=btn_text,
                                       font=self.font(11), command=self.show_legal_info)
        self.legal_btn.pack(side="right", padx=self.s(6))
        # шапка: логотип, название, подпись
        logo = logo_image(self.s(46))
        if logo is not None:
            self.logo_image = ctk.CTkImage(light_image=logo, dark_image=logo,
                                          size=(logo.width, logo.height))
            ctk.CTkLabel(header, image=self.logo_image).pack(side="left", padx=self.s(12), pady=8)
        else:  # если файла нет — остаётся текстовый знак
            ctk.CTkLabel(header, text="▶", font=self.font(20, True),
                         text_color=palette["text"]).pack(side="left", padx=self.s(12), pady=12)
        ctk.CTkLabel(header, text="Видеоскачиватель", font=self.font(20, True),
                     text_color=palette["text"]).pack(side="left", padx=self.s(10), pady=12)
        ctk.CTkLabel(header, text="ссылка → проверка → выбор качества", font=self.font(11),
                     text_color=palette["muted"]).pack(side="left", padx=4)

        # ссылка
        url_row = ctk.CTkFrame(self.root, corner_radius=12, fg_color=palette["card"])
        url_row.pack(fill="x", padx=self.s(margin), pady=(0, self.s(gap)))
        self.url_var = ctk.CTkEntry(url_row, placeholder_text="Вставь ссылку на видео", height=self.s(40),
                                    fg_color=palette["inner"], border_color=palette["border"],
                                    text_color=palette["text"])
        self.url_var.pack(side="left", fill="x", expand=True, padx=self.s(12), pady=10)
        self.url_var.bind("<Return>", lambda _event: self.check())
        self.enable_paste(self.url_var, self.paste_url)
        self.enable_select_all(self.url_var)
        self.queue_add_btn = None
        self.queue_paste_btn = None
        if self.queue_enabled:
            self.queue_paste_btn = ctk.CTkButton(url_row, text="⧕ Вставить несколько", width=self.s(160),
                                                height=self.s(40), corner_radius=10, fg_color=palette["idle"],
                                                hover_color=palette["accent_soft"], text_color=btn_text,
                                                font=self.font(12), command=self.open_queue_paste)
            self.queue_paste_btn.pack(side="right", padx=self.s(6), pady=10)
            self.queue_add_btn = ctk.CTkButton(url_row, text="＋ в очередь", width=self.s(120),
                                              height=self.s(40), corner_radius=10, fg_color=palette["accent_light"],
                                              hover_color=palette["accent_soft"], text_color=btn_text,
                                              font=self.font(12, True), command=self.add_from_field)
            self.queue_add_btn.pack(side="right", padx=self.s(6), pady=10)
        ctk.CTkButton(url_row, text="Проверить", width=self.s(130), height=self.s(40), corner_radius=10,
                      fg_color=palette["accent"], hover_color=palette["accent_soft"], text_color="#ffffff",
                      font=self.font(13, True), command=self.check).pack(side="right", padx=self.s(12), pady=10)

        # предпросмотр: обычная форма (превью + качество) или список очереди
        preview = ctk.CTkFrame(self.root, corner_radius=12, fg_color=palette["card"])
        preview.pack(fill="both", expand=True, padx=self.s(margin), pady=(0, self.s(gap)))

        self.queue_view = ctk.CTkFrame(preview, corner_radius=10, fg_color=palette["inner"])
        self.queue_view.pack_forget()

        self.preview_view = ctk.CTkFrame(preview, fg_color="transparent")
        self.preview_view.pack(fill="both", expand=True)

        self.thumb_label = ctk.CTkLabel(self.preview_view, text="")
        self.thumb_label.grid(row=0, column=0, rowspan=2, sticky="n", padx=self.s(12), pady=self.s(12))

        meta = ctk.CTkFrame(self.preview_view, corner_radius=10, fg_color=palette["inner"])
        meta.grid(row=0, column=1, sticky="nsew", padx=self.s(12), pady=self.s(12))
        self.meta_title = ctk.CTkLabel(meta, text="Сначала проверь ссылку", font=self.font(16, True),
                                       text_color=palette["text"], justify="left", wraplength=self.s(520))
        self.meta_title.pack(fill="x", padx=10, pady=(8, 4))
        self.meta_details = ctk.CTkLabel(meta, text="", font=self.font(11), text_color=palette["muted"],
                                         justify="left", wraplength=self.s(520))
        self.meta_details.pack(fill="x", padx=10)

        # варианты качества
        quality = ctk.CTkFrame(self.preview_view, corner_radius=10, fg_color=palette["inner"])
        quality.grid(row=1, column=1, sticky="nsew", padx=self.s(12), pady=(0, self.s(12)))
        self.preview_view.rowconfigure(1, weight=1)
        self.preview_view.columnconfigure(1, weight=1)

        ctk.CTkLabel(quality, text="Как качать", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=10, pady=(8, 4))
        self.options_canvas = ctk.CTkScrollableFrame(quality, fg_color=palette["deep"], corner_radius=8)
        self.options_canvas.pack(fill="both", expand=True, padx=10, pady=(0, 8))

        # нижняя панель
        bottom = ctk.CTkFrame(self.root, corner_radius=12, fg_color=palette["card"])
        bottom.pack(fill="x", padx=self.s(margin), pady=(0, self.s(gap)))

        self.out_var = ctk.CTkEntry(bottom, height=self.s(34), fg_color=palette["inner"],
                                    border_color=palette["border"], text_color=palette["text"])
        self.out_var.insert(0, default_out_dir())
        self.out_var.pack(side="left", fill="x", expand=True, padx=self.s(12), pady=8)
        self.enable_paste(self.out_var, lambda: self.paste_into(self.out_var, "папку"))
        self.enable_select_all(self.out_var)
        ctk.CTkButton(bottom, text="Папка", width=self.s(90), height=self.s(34), corner_radius=8,
                      fg_color=palette["accent_soft"], hover_color=palette["accent"], text_color="#ffffff",
                      command=self.pick_folder).pack(side="left", padx=6)

        self.audio_only = ctk.CTkCheckBox(bottom, text="Только звук (mp3)", font=self.font(11),
                                         text_color=palette["text"])
        self.audio_only.pack(side="left", padx=8)
        self.all_playlist = ctk.CTkCheckBox(bottom, text="Весь плейлист", font=self.font(11),
                                           text_color=palette["text"])
        self.all_playlist.pack(side="left", padx=4)

        self.cookies_var = ctk.CTkOptionMenu(bottom, values=COOKIE_SOURCES, width=self.s(130),
                                            fg_color=palette["idle"], text_color=btn_text,
                                            button_color=palette["accent"], button_hover_color=palette["accent_soft"])
        saved_cfg = load_config()
        self.cookies_var.set(saved_cfg.get("cookies_source", "не нужны"))
        self.cookies_var.pack(side="left", padx=8)
        self.cookie_file = saved_cfg.get("cookies_file", "")
        ctk.CTkButton(bottom, text="Cookies…", width=self.s(90), height=self.s(34), corner_radius=8,
                      fg_color=palette["accent_soft"], hover_color=palette["accent"], text_color="#ffffff",
                      command=self.pick_cookies).pack(side="left")
        # Одна кнопка вместо догадок: сама находит браузеры и объясняет, что делать.
        ctk.CTkButton(bottom, text="Войти через cookies", width=self.s(150), height=self.s(34),
                      corner_radius=8, fg_color=palette["idle"], hover_color=palette["accent_soft"],
                      text_color=palette["text"], font=self.font(10),
                      command=lambda: self.open_cookies_help()).pack(side="left", padx=6)

        self.status_label = ctk.CTkLabel(self.root, text="Готово", font=self.font(11),
                                        text_color=palette["muted"], justify="left")
        self.status_label.pack(fill="x", padx=self.s(margin), pady=(2, 2))

        actions = ctk.CTkFrame(self.root, corner_radius=12, fg_color=palette["card"])
        actions.pack(fill="x", padx=self.s(margin), pady=(0, self.s(gap)))
        self.download_btn = ctk.CTkButton(actions, text="Скачать", width=self.s(180), height=self.s(44),
                                         corner_radius=10, fg_color=palette["accent"],
                                         hover_color=palette["accent_soft"], text_color="#ffffff",
                                         font=self.font(14, True), command=self.start)
        self.download_btn.pack(side="left", padx=12, pady=8)
        self.cancel_btn = ctk.CTkButton(actions, text="Отменить", width=self.s(120), height=self.s(44),
                                       corner_radius=10, fg_color=palette["neutral"],
                                       hover_color=palette["neutral_soft"], text_color=btn_text,
                                       command=self.cancel)
        self.cancel_btn.pack(side="left", padx=6)
        self.pause_btn = ctk.CTkButton(actions, text="Пауза", width=self.s(120), height=self.s(44),
                                       corner_radius=10, fg_color=palette["neutral"],
                                       hover_color=palette["neutral_soft"], text_color=btn_text,
                                       font=self.font(12), command=self.toggle_pause)
        self.pause_btn.pack(side="left", padx=6)
        ctk.CTkButton(actions, text="Открыть папку", width=self.s(140), height=self.s(44), corner_radius=10,
                      fg_color=palette["neutral"], hover_color=palette["neutral_soft"], text_color=btn_text,
                      command=self.open_folder).pack(side="left", padx=6)

        # Трекер готовности: один зелёный индикатор — сколько уже готово и сколько осталось.
        tracker = ctk.CTkFrame(self.root, corner_radius=12, fg_color=palette["card"])
        tracker.pack(fill="x", padx=self.s(margin), pady=(0, self.s(gap)))

        ready_row = ctk.CTkFrame(tracker, corner_radius=8, fg_color=palette["inner"])
        ready_row.pack(fill="x", padx=self.s(10), pady=self.s(8))
        self.ready_label = ctk.CTkLabel(ready_row, text="Готовность: 0 из 1", font=self.font(12, True),
                                        text_color=palette["text"], justify="left")
        self.ready_label.pack(side="left", padx=6)
        self.ready_bar = ctk.CTkProgressBar(ready_row, height=self.s(14), corner_radius=6,
                                           fg_color=palette["deep"], progress_color=palette["green"])
        self.ready_bar.set(0)
        self.ready_bar.pack(side="right", fill="x", expand=True, padx=6)

        # Скорость и уточнения — обычная строка текста, второй полоски нет
        self.speed_label = ctk.CTkLabel(tracker, text="Файл не начат", font=self.font(10),
                                        text_color=palette["muted"], justify="left")
        self.speed_label.pack(fill="x", padx=self.s(10), pady=(0, self.s(4)))

        self.merge_label = ctk.CTkLabel(tracker, text="", font=self.font(11, True),
                                        text_color=palette["green"], justify="left")
        self.merge_label.pack(fill="x", padx=self.s(10), pady=(0, self.s(6)))

        # Лог показываем только если включено в настройках (по умолчанию — нет)
        self.log_box = None
        if self.show_logs:
            self.log_box = ctk.CTkTextbox(self.root, height=self.s(60), font=("Consolas", 10),
                                         fg_color=palette["log"], text_color=palette["text"])
            self.log_box.pack(fill="x", padx=self.s(margin), pady=(0, self.s(12)))

        # Если очередь включена — сразу показываем её таблицу (пустую, с подсказкой)
        if self.queue_enabled:
            self.show_queue_view()

        self.apply_window_size()

    # --- элементы интерфейса

    def render_options(self) -> None:
        for button in self.option_buttons:
            button.destroy()
        self.option_buttons = []
        palette = theme_palette(self.theme)

        if not self.options:
            ctk.CTkLabel(self.options_canvas, text="Варианты появятся после проверки ссылки",
                         font=self.font(11), text_color=palette["muted"]).pack(padx=8, pady=6)
            return

        for option in self.options:
            is_selected = self.selected is option
            button = ctk.CTkButton(
                self.options_canvas,
                text=f"{option['label']}   ·   {option['note']}",
                height=self.s(34),
                corner_radius=8,
                fg_color=palette["accent"] if is_selected else palette["idle"],
                hover_color=palette["accent_soft"],
                text_color="#ffffff" if is_selected else palette["text"],
                border_width=1,
                border_color=palette["accent"] if is_selected else palette["border"],
                font=self.font(11, is_selected),
                anchor="w",
                command=lambda opt=option: self.select_option(opt),
            )
            button.pack(fill="x", padx=6, pady=4)
            self.option_buttons.append(button)

    def select_option(self, option: dict) -> None:
        self.selected = option
        self.render_options()
        self.set_status(f"Выбрано: {option['label']}")

    # --- служебное

    def enable_paste(self, widget, action) -> None:
        """Вставка работает при любой раскладке: Tk на Windows не привязывает вставку
        к «Control-v», а к символу, который даёт клавиатура. Ловим и латинскую V,
        и кириллическую В (keysym Cyrillic_ve), и физическое нажатие клавиши."""
        for combo in ("<Control-v>", "<Control-V>", "<Control-Cyrillic_ve>", "<Control-Cyrillic_VE>"):
            try:
                widget.bind(combo, lambda _event, a=action: a())
            except Exception:
                pass

        widget.bind("<KeyPress>", lambda event: self.paste_key(event, action))

    def select_all_in(self, widget) -> None:
        """Выделяет всё содержимое поля или текстового окна."""
        try:
            if hasattr(widget, "select_range"):      # CTkEntry
                widget.select_range(0, "end")
            elif hasattr(widget, "tag_add"):         # CTkTextbox
                widget.tag_add("sel", "1.0", "end-1c")
        except Exception:
            pass

    def enable_select_all(self, widget) -> None:
        """Ctrl+A выделяет всё содержимое поля.

        В Tk у поля ввода такой связи нет (Ctrl+A ничего не делает), поэтому
        добавляем её сами: и по keysym, и по физической клавише — так работает
        и на русской, и на английской раскладке.
        """

        def select_all(_event=None):
            self.select_all_in(widget)
            return "break"  # не даём Tk обработать Ctrl+A ещё раз

        for combo in ("<Control-a>", "<Control-A>", "<Control-Cyrillic_a>", "<Control-Cyrillic_A>"):
            try:
                widget.bind(combo, select_all)
            except Exception:
                pass

        # страховка по физической клавише (keycode 65 = A)
        def on_key(event):
            if (event.state & 0x04) and event.keycode == 65:
                return select_all()
            return None

        try:
            widget.bind("<KeyPress>", on_key, add=True)
        except Exception:
            pass

    def paste_key(self, event, action) -> None:
        """Ctrl+V или Ctrl+В (русская раскладка) — вставка. Проверка по keysym и keycode,
        потому что при кириллице Tk отдаёт keysym 'Cyrillic_ve' вместо 'v'."""
        if not (event.state & 0x04):
            return
        keysym = (event.keysym or "").lower()
        if keysym not in ("v", "cyrillic_ve") and event.keycode != 86:
            return
        # защита от двойной вставки, если Tk сам обработал Ctrl+V
        if time.time() - getattr(self, "_last_paste_ts", 0.0) < 0.4:
            return
        self._last_paste_ts = time.time()
        action()

    def paste_into(self, widget, what: str = "текст") -> None:
        """Вставляет содержимое буфера в поле, независимо от раскладки клавиатуры."""
        try:
            text = self.root.clipboard_get().strip()
        except Exception:
            text = ""
        if not text:
            self.set_status(f"Буфер обмена пуст — скопируй {what} и нажми Ctrl+В")
            return
        text = text.strip('"').strip()
        widget.delete(0, "end")
        widget.insert(0, text)
        self.set_status(f"Вставлено из буфера: {text[:60]}")

    def paste_url(self) -> None:
        """Вставка из буфера обмена: работает независимо от раскладки клавиатуры."""
        self.paste_into(self.url_var, "ссылку")

    def pick_folder(self) -> None:
        folder = self.filedialog.askdirectory(initialdir=self.out_var.get() or str(app_root()))
        if folder:
            self.out_var.set(folder)

    def open_folder(self) -> None:
        folder = self.out_var.get().strip() or default_out_dir()
        Path(folder).mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(folder)
        except Exception as exc:
            self.set_status(f"Не открыл папку: {exc}")

    def pick_cookies(self) -> None:
        path = self.filedialog.askopenfilename(
            title="Файл cookies (формат Netscape, .txt)",
            filetypes=[("Cookies", "*.txt"), ("Все файлы", "*.*")],
        )
        if path:
            self.cookie_file = path
            self.cookies_var.set("файл cookies.txt")
            self.log(f"Файл cookies: {path}")

    def log(self, msg: str) -> None:
        self.jobs.put(("log", msg))

    def set_status(self, text: str) -> None:
        self.status_label.configure(text=text)
        append_log(text)

    def poll_jobs(self) -> None:
        while not self.jobs.empty():
            item = self.jobs.get()
            if item[0] == "log":
                if self.log_box is not None and self.log_box.winfo_exists():
                    self.log_box.insert("end", item[1] + "\n")
                    self.log_box.see("end")
            elif item[0] == "progress":
                self.progress_value = item[1] / 100
                self.speed_label.configure(text=item[2])
                self.status_label.configure(text=item[2])
            elif item[0] == "ready":
                self.ready_value = item[1] / 100
                self.ready_bar.set(self.ready_value)
                self.ready_label.configure(text=item[2])
            elif item[0] == "item_ready":
                # качание одного элемента очереди: своя полоса + общий трекер
                _, entry, percent = item
                entry["percent"] = percent
                self.paint_row(entry)
                self.update_queue_tracker()
            elif item[0] == "queue_repaint":
                self.paint_row(item[1])
            elif item[0] == "queue_reorder":
                if getattr(self, "queue_active", False):
                    self.render_queue()
            elif item[0] == "queue_tracker":
                self.update_queue_tracker()
            elif item[0] == "queue_start":
                self.start_queue()
            elif item[0] == "note":
                if getattr(self, "update_note", None) is not None and self.settings_window \
                        and self.settings_window.winfo_exists():
                    self.update_note.configure(text=item[1])
                append_log(item[1])
            elif item[0] == "merge":
                self.merge_label.configure(text=item[2],
                                          text_color=theme_palette(self.theme)["muted"] if item[1] == "start"
                                          else theme_palette(self.theme)["green"])
            elif item[0] == "status":
                self.set_status(item[1])
            elif item[0] == "queue_done":
                self.download_btn.configure(state="normal")
                if not any(entry["status"] == "качается" for entry in self.queue):
                    ready = sum(1 for entry in self.queue if entry["status"] == "готово")
                    self.set_status(f"Очередь закончена: готово {ready} из {len(self.queue)}")
            elif item[0] == "install_result":
                _, ok, message, path = item
                self.set_status(message)
                append_log(message)
                if ok:
                    self.set_status(
                        f"Установлено в {path}. Теперь запускайте программу "
                        f"через ярлык «Видеоскачиватель» на рабочем столе. "
                        f"Это окно закроется через 3 секунды."
                    )
                    try:
                        self.root.after(3000, self.root.destroy)
                    except Exception:
                        pass
            elif item[0] == "preview":
                if item[1] == self.check_token:
                    self.show_preview(item[2])
            elif item[0] == "check_failed":
                if item[1] == self.check_token:
                    hint = item[2] or "Ссылка не читается — проверь адрес, VPN или вход в аккаунт"
                    self.set_status(hint)
                    # Решаем по ИСХОДНОЙ ошибке, а не по переведённому тексту.
                    raw = item[3] if len(item) > 3 else ""
                    if self.offer_cookies_for(raw):
                        self.log("Похоже, нужен вход в аккаунт — открыл окно «Войти через cookies».")
            elif item[0] == "done":
                self.download_btn.configure(state="normal")
                self.cancel_btn.configure(state="disabled")
                self.pause_btn.configure(state="disabled", text="Пауза")
                if item[1]:
                    self.set_status(f"Сохранено: {item[1]}")
                    self.log(item[1])
                    self.record_history(item[1])
                else:
                    self.set_status("Скачивание не завершилось")
        self.root.after(200, self.poll_jobs)

    def show_preview(self, summary: dict, reuse_thumb: bool = False) -> None:
        self.preview = summary
        palette = theme_palette(self.theme)
        details = []
        if summary.get("uploader"):
            details.append(f"Канал: {summary['uploader']}")
        if summary.get("duration"):
            details.append(f"Длительность: {human_duration(summary['duration'])}")
        if summary["kind"] == "playlist":
            details.append(f"Плейлист: {summary['count']} видео")
        elif summary.get("view_count"):
            details.append(f"Просмотров: {summary['view_count']}")
        if summary.get("upload_date"):
            details.append(f"Дата: {summary['upload_date']}")

        self.meta_title.configure(text=summary["title"])
        self.meta_details.configure(text=" · ".join(details), text_color=palette["muted"])

        if not reuse_thumb:
            self.thumb_path = load_thumbnail(summary.get("thumbnail") or "", summary.get("id") or summary["title"])
        if self.thumb_path:
            try:
                from PIL import Image

                image = Image.open(self.thumb_path)
                image.thumbnail((self.s(300), self.s(190)))
                self.thumb_image = ctk.CTkImage(light_image=image, dark_image=image, size=image.size)
                self.thumb_label.configure(image=self.thumb_image)
            except Exception as exc:
                self.log(f"Превью не показали: {exc}")

        self.options = quality_options(summary, self.ffmpeg)
        if self.selected not in self.options:
            self.selected = self.options[0]
        self.render_options()
        self.set_status("Проверено — выбери вариант и жми «Скачать»")

    # --- действия

    def current_speed_limit(self) -> int:
        """Сколько КБ/с разрешено качать. 0 — не ограничивать никак."""
        cfg = load_config()
        if cfg.get("speed_limit_enabled") and int(cfg.get("speed_limit_kb") or 0) > 0:
            return int(cfg["speed_limit_kb"])
        return 0

    # --- правовая информация

    def ensure_legal_notice(self) -> None:
        """При первом запуске показывает условия. Согласие хранится в конфиге."""
        if is_accepted():
            return
        show_legal_dialog(self, "first")
        self.set_status(legal_hint())

    def show_legal_info(self) -> None:
        """Кнопка «⚖ Права» в шапке: полный текст условий в любой момент."""
        if self.legal_window is not None and self.legal_window.winfo_exists():
            self.legal_window.lift()
            return
        show_legal_dialog(self, "info")

    def check(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            self.set_status("Вставь ссылку")
            return

        # обычная проверка возвращает прежнюю форму с превью и качеством
        if self.queue_active:
            self.show_normal_view()

        cfg = load_config()
        cfg["last_url"] = url
        cfg["cookies_source"] = self.cookies_var.get()
        cfg["cookies_file"] = self.cookie_file
        save_config(cfg)

        source = self.cookies_var.get()
        cookie_file = self.cookie_file
        want_playlist = bool(self.all_playlist.get())
        self.check_token += 1
        token = self.check_token
        self.check_cancel.clear()
        self.cancel_btn.configure(state="normal")
        self.merge_label.configure(text="")
        self.set_status("Проверяю ссылку… (обычно несколько секунд)")
        started = time.time()

        def worker() -> None:
            try:
                info = _active_probe()(url, source, cookie_file, want_playlist)
                if token == self.check_token:
                    self.jobs.put(("preview", token, info))
            except Exception as exc:
                if token == self.check_token:
                    self.jobs.put(("log", f"Проверка не прошла: {exc}"))
                    # Третьим элементом передаём исходную ошибку: по ней решаем,
                    # нужен ли вход в аккаунт (переведённый текст для этого не годится).
                    self.jobs.put(("check_failed", token, friendly_error(exc), str(exc)))

        threading.Thread(target=worker, daemon=True).start()

        def watchdog(step: int = 0) -> None:
            """Не даёт зависнуть: если ответа нет — подсказываем, что делать."""
            if token != self.check_token or self.preview is not None:
                return  # проверка уже завершена или заменена новой
            if self.downloader is not None and not self.downloader.cancel.is_set():
                return  # идёт скачивание, не мешаем
            waited = int(time.time() - started)
            if step == 0:
                self.set_status(f"Проверка идёт {waited} с… Если сайт требует VPN или вход — нажми «Отменить»")
                self.root.after(20000, lambda: watchdog(1))
            else:
                self.set_status(
                    f"Проверка не отвечает ({waited} с). Нужен VPN, cookies или вход в аккаунт — "
                    "нажми «Отменить» и попробуй другую ссылку"
                )

        self.root.after(12000, lambda: watchdog(0))

    def start(self) -> None:
        if not is_accepted():
            self.set_status("Сначала прими правовую информацию: кнопка «⚖ Права» в шапке")
            self.ensure_legal_notice()
            return
        if self.queue_active and self.queue:
            self.start_queue()
            return

        url = self.url_var.get().strip()
        if not url:
            self.set_status("Вставь ссылку")
            return
        if not self.selected and not self.audio_only.get():
            self.set_status("Сначала нажми «Проверить» и выбери качество")
            return

        out_dir = self.out_var.get().strip() or default_out_dir()
        Path(out_dir).mkdir(parents=True, exist_ok=True)

        fmt = self.selected["fmt"] if self.selected else QUALITY_FORMATS["max"]
        cfg = load_config()
        cfg["out_dir"] = out_dir
        cfg["cookies_source"] = self.cookies_var.get()
        cfg["cookies_file"] = self.cookie_file
        save_config(cfg)

        # Ограничение скорости: только если галочка включена
        speed_limit = self.current_speed_limit()

        total = int(self.preview.get("count") or 1) if self.preview else 1
        expected_bytes = int(self.selected.get("bytes") or 0) if self.selected else 0
        if self.audio_only.get():
            tag = "звук"
        elif self.selected and self.selected.get("height"):
            tag = f"{self.selected['height']}p"
        else:
            tag = "max"

        self.downloader = Downloader(
            out_dir,
            fmt,
            bool(self.audio_only.get()),
            "mp4",
            bool(self.all_playlist.get()),
            self.cookies_var.get(),
            self.cookie_file,
            lambda msg: self.jobs.put(("log", msg)),
            lambda pct, msg: self.jobs.put(("progress", pct, msg)),
            lambda pct, text: self.jobs.put(("ready", pct, text)),
            lambda state, text: self.jobs.put(("merge", state, text)),
            total,
            expected_bytes,
            speed_limit,
            quality_tag=tag,
            video_id=(self.preview or {}).get("id", ""),
        )
        self.downloader.pause = self.pause_event
        self.download_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.pause_btn.configure(state="normal", text="Пауза")
        self.ready_bar.set(0)
        if expected_bytes:
            self.ready_label.configure(text=f"Готовность: 0 из {human_size(expected_bytes)}")
        elif total > 1:
            self.ready_label.configure(text=f"Готовность: 0 из {total} видео")
        else:
            self.ready_label.configure(text="Готовность: 0 из 1 (размер уточняется)")
        self.speed_label.configure(text="Скачиваю…")
        if speed_limit:
            self.speed_label.configure(text=f"Ограничение скорости: {speed_limit} КБ/с")
        self.merge_label.configure(text="Видео и звук скачиваются отдельно — ffmpeg склеит их в конце")

        def worker() -> None:
            try:
                path = self.downloader.run(url)
                self.jobs.put(("done", path))
            except Exception as exc:
                self.jobs.put(("log", f"Ошибка: {exc}"))
                self.jobs.put(("log", friendly_error(exc)))
                append_log("Подробности: " + " | ".join(traceback.format_exc().splitlines()[-4:]))
                self.jobs.put(("done", None))

        threading.Thread(target=worker, daemon=True).start()

    def cancel(self) -> None:
        if self.downloader:
            self.downloader.cancel.set()
            self.downloader.pause.clear()
            self.log("Отмена запрошена… недокачанные файлы будут удалены.")
        self.queue_stop.set()  # очередь тоже останавливается
        self.pause_event.clear()
        self.check_token += 1  # обрывает зависшую проверку ссылки
        self.download_btn.configure(state="normal")
        self.pause_btn.configure(state="disabled", text="Пауза")
        self.merge_label.configure(text="")

        cleared = 0
        if self.queue_active and self.queue:
            cleared = self.clear_queue()
        if cleared:
            self.set_status(
                f"Остановлено: очередь очищена ({cleared} ссылка(ок)). "
                "Можно вставлять новые — уже скачанное осталось в журнале"
            )
        else:
            self.set_status("Остановлено")

    def toggle_pause(self) -> None:
        """Пауза оставляет уже скачанное в файле, возобновление — продолжает с того же места."""
        if not self.downloader and not self.queue_running:
            return
        if self.pause_event.is_set():
            self.pause_event.clear()
            if self.downloader:
                self.downloader.pause = self.pause_event
            self.pause_btn.configure(text="Пауза")
            self.set_status("Возобновляю качание…")
        else:
            self.pause_event.set()
            if self.downloader:
                self.downloader.pause = self.pause_event
            self.pause_btn.configure(text="Возобновить")
            self.set_status("Пауза: качание остановлено, уже скачанное сохранено")

    def record_history(self, path: str) -> None:
        """Пишет запись в журнал скачиваний, если история включена."""
        try:
            cfg = load_config()
            if not cfg.get("history_enabled", True):
                return
            file = Path(path)
            kind = "звук" if self.audio_only.get() else ("плейлист" if self.all_playlist.get() else "видео")
            title = (self.preview or {}).get("title") or file.stem
            add_record(title, self.url_var.get().strip(), kind, str(file),
                       file.stat().st_size if file.is_file() else 0, self.cookies_var.get())
        except Exception as exc:
            self.log(f"В журнал скачиваний не записал: {exc}")

    def run(self) -> None:
        self.root.mainloop()
