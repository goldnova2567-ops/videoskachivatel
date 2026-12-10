"""Окно «Войти через cookies»: объясняет, что можно сделать, и делает это за пару кликов.

Главное правило: не обещать невозможного. Chrome, Edge, Vivaldi и Brave с версии 127
шифруют cookies App-Bound Encryption (`v20`), и сторонней программе их не прочитать —
это не наша ошибка и не ошибка yt-dlp. Поэтому окно:
  1. само находит установленные браузеры и честно показывает, какой читается;
  2. предлагает выбрать то, что реально сработает, одной кнопкой;
  3. если автоматически ничего не выходит — ведёт по двум шагам с экспортом в `cookies.txt`.
"""

from __future__ import annotations

from pathlib import Path

import customtkinter as ctk

from core import cookies
from core.palette import theme_palette
from gui.dialogs import fit_to_content, make_dialog

EXPORT_HINT = (
    "Файл cookies.txt — это почти пароль от аккаунта. Никому его не передавай, "
    "после использования удали."
)


class CookiesMixin:
    """Кнопка «Войти через cookies» в главном окне и окно помощи."""

    # --- вход в окно

    def open_cookies_help(self, reason: str = "") -> None:
        """Открывает окно помощи. `reason` — короткая причина, почему оно открылось."""
        window = getattr(self, "cookies_window", None)
        if window is not None and window.winfo_exists():
            window.lift()
            return

        palette = theme_palette(self.theme)
        window = make_dialog(self, "Войти через cookies", self.s(520), self.s(520))
        self.cookies_window = window
        window.protocol("WM_DELETE_WINDOW", window.destroy)

        ctk.CTkLabel(window, text="Нужен вход в аккаунт", font=self.font(16, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(12, 2))

        intro = reason or (
            "YouTube иногда просит войти в аккаунт: возрастное видео, приватное, "
            "или проверка «не робот». В обычном случае cookies не нужны — видео "
            "качается и так."
        )
        ctk.CTkLabel(window, text=intro, font=self.font(11), text_color=palette["muted"],
                     justify="left", wraplength=self.s(470)).pack(fill="x", padx=14)

        # --- что установлено на компьютере
        ctk.CTkLabel(window, text="Что нашлось на компьютере", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(10, 2))

        self.cookies_list = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["inner"])
        self.cookies_list.pack(fill="x", padx=14)
        self.cookies_note = ctk.CTkLabel(
            window, text="Проверяю браузеры…", font=self.font(10),
            text_color=palette["muted"], justify="left", wraplength=self.s(470))
        self.cookies_note.pack(fill="x", padx=14, pady=(4, 0))

        # --- ручной путь
        ctk.CTkLabel(window, text="Если автоматически не получилось", font=self.font(12, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(10, 2))
        steps = "\n".join(cookies.help_steps())
        ctk.CTkLabel(window, text=steps, font=self.font(10), text_color=palette["muted"],
                     justify="left", wraplength=self.s(470)).pack(fill="x", padx=14)
        ctk.CTkLabel(window, text=EXPORT_HINT, font=self.font(9), text_color=palette["accent"],
                     justify="left", wraplength=self.s(470)).pack(fill="x", padx=14, pady=(4, 0))

        # --- кнопки
        buttons = ctk.CTkFrame(window, corner_radius=8, fg_color=palette["inner"])
        buttons.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkButton(buttons, text="Выбрать файл cookies.txt…", width=self.s(200), height=self.s(34),
                      corner_radius=10, fg_color=palette["accent"],
                      hover_color=palette["accent_soft"], text_color="#ffffff",
                      font=self.font(11, True), command=self.pick_cookies).pack(side="left", padx=6, pady=6)
        ctk.CTkButton(buttons, text="Закрыть", width=self.s(110), height=self.s(34), corner_radius=10,
                      fg_color=palette["idle"], hover_color=palette["accent_soft"],
                      text_color=palette["text"], font=self.font(11),
                      command=window.destroy).pack(side="left", padx=6, pady=6)

        fit_to_content(self, window, self.s(520))
        # Поиск браузеров читает базы с диска — делаем это после показа окна.
        # Размер подгоняем и после заполнения: иначе внизу остаётся пустая полоса.
        window.after(120, lambda: self._fill_browser_list(window, palette))

    # --- список браузеров

    def _fill_browser_list(self, window, palette) -> None:
        """Показывает найденные браузеры и кнопку для того, который читается."""
        container = getattr(self, "cookies_list", None)
        if container is None or not container.winfo_exists():
            return
        for widget in container.winfo_children():
            widget.destroy()

        try:
            found = cookies.installed_browsers()
        except Exception as exc:
            found = []
            self.log(f"Ошибка поиска браузеров: {exc}")

        if not found:
            ctk.CTkLabel(container, text="Браузеры не найдены — используй файл cookies.txt.",
                         font=self.font(10), text_color=palette["muted"],
                         justify="left", wraplength=self.s(450)).pack(fill="x", padx=10, pady=8)
        else:
            for item in found:
                usable = item["usable"]
                row = ctk.CTkFrame(container, corner_radius=6, fg_color="transparent")
                row.pack(fill="x", padx=6, pady=2)
                mark = "✓" if usable else "×"
                color = palette["green"] if usable else palette["muted"]
                ctk.CTkLabel(row, text=mark, font=self.font(11, True), width=self.s(18),
                             text_color=color).pack(side="left")
                ctk.CTkLabel(row, text=item["name"], font=self.font(11, True), width=self.s(70),
                             text_color=palette["text"], anchor="w").pack(side="left")
                ctk.CTkLabel(row, text=item["reason"], font=self.font(9), text_color=palette["muted"],
                             justify="left", anchor="w", wraplength=self.s(250)).pack(side="left", fill="x", expand=True)
                if usable:
                    ctk.CTkButton(row, text="Взять", width=self.s(70), height=self.s(26),
                                  corner_radius=8, fg_color=palette["accent"],
                                  hover_color=palette["accent_soft"], text_color="#ffffff",
                                  font=self.font(10, True),
                                  command=lambda name=item["name"]: self.use_browser_cookies(name)
                                  ).pack(side="right", padx=4, pady=2)

        # Итог под списком: что выбрать
        best = next((b for b in found if b["usable"]), None)
        if best:
            text = (f"Проще всего взять cookies из {best['name']} — нажми «Взять». "
                    "После этого программа запомнит выбор.")
        elif found:
            text = ("Ни один браузер сейчас не читается: Chrome, Edge и Vivaldi защищают cookies "
                    "от других программ. Используй файл cookies.txt — это два клика в браузере.")
        else:
            text = "Выбери файл cookies.txt кнопкой ниже."
        if getattr(self, "cookies_note", None) is not None and self.cookies_note.winfo_exists():
            self.cookies_note.configure(text=text)

        # Список только что изменил высоту — подгоняем окно под новое содержимое,
        # иначе под кнопками остаётся пустая полоса.
        if window is not None and window.winfo_exists():
            window.after(60, lambda: fit_to_content(self, window, self.s(520)))

    # --- действия

    def use_browser_cookies(self, browser: str) -> None:
        """Пользователь нажал «Взять» у браузера: запоминаем и сразу проверяем ссылку."""
        self.cookies_var.set(browser)
        cfg = self._save_cookies_choice(browser, self.cookie_file)
        self.log(f"Cookies: выбрано «{browser}»")
        window = getattr(self, "cookies_window", None)
        if window is not None and window.winfo_exists():
            window.destroy()
        if self.url_var.get().strip():
            self.set_status(f"Cookies из {browser}: проверяю ссылку…")
            self.check()
        else:
            self.set_status(f"Cookies из {browser}: вставь ссылку и нажми «Проверить»")

    def _save_cookies_choice(self, source: str, cookie_file: str) -> dict:
        from core.config import load_config, save_config

        cfg = load_config()
        cfg["cookies_source"] = source
        cfg["cookies_file"] = cookie_file
        save_config(cfg)
        return cfg

    def offer_cookies_for(self, error_text: str) -> bool:
        """Если ошибка про вход — открыть окно помощи. Возвращает True, если открыли.

        Вызывается из обработчика ошибок проверки: пользователь не должен сам
        догадываться, что делать с «Sign in to confirm you're not a bot».
        """
        from core.utils import needs_login

        if not needs_login(Exception(error_text)):
            return False
        self.open_cookies_help(reason=error_text[:180])
        return True


def describe_browsers() -> str:
    """Строка для лога о том, что нашлось (без показа путей пользователя в интерфейсе)."""
    return cookies.summary()
