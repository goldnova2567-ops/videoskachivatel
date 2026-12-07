r"""Установщик Видеоскачивателя — отдельная программа.

Отличия от portable-версии:
 - спрашивает, куда установить (можно выбрать папку кнопкой «Обзор…»);
 - берёт exe либо из соседней папки (Видеоскачиватель-<версия>-portable.exe),
   либо скачивает его с GitHub релиза с прогрессом;
 - создаёт папку установки, data\, Скачанное\, Uninstall.bat, ярлык;
 - после установки предлагает запустить программу и закрывается сам.
"""

from __future__ import annotations

import os
import shutil
import sys
import threading
import urllib.request
from pathlib import Path

import customtkinter as ctk

from core.brand import apply_window_icon, logo_image
from core.config import APP_NAME, APP_VERSION
from core.installer import (APP_DIR_NAME, EXE_NAME, default_install_dir, display_install_path,
                            install, normalize_install_path, system_requirements)
from core.legal import SHORT_NOTICE

RELEASE_URL = (
    "https://github.com/goldnova2567-ops/videoskachivatel/releases/download/"
    f"v{APP_VERSION}/Videoskachivatel-{APP_VERSION}-portable.exe"
)


def portable_next_to_me() -> Path | None:
    """Если рядом лежит portable- exe — используем его, интернет не нужен."""
    here = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    for name in (f"Видеоскачиватель-{APP_VERSION}-portable.exe", "Видеоскачиватель.exe"):
        candidate = here / name
        if candidate.is_file() and candidate.stat().st_size > 5_000_000:
            return candidate
    return None


class Installer:
    def __init__(self) -> None:
        ctk.set_appearance_mode("light")
        self.root = ctk.CTk()
        self.root.title(f"Установщик {APP_NAME} {APP_VERSION}")
        self.root.geometry("560x500")
        apply_window_icon(self.root)  # значок логотипа в заголовке окна
        self.source = portable_next_to_me()
        self.result: Path | None = None

        self._build()

    def _build(self) -> None:
        head = ctk.CTkFrame(self.root, corner_radius=10)
        head.pack(fill="both", expand=True, padx=14, pady=14)

        title_row = ctk.CTkFrame(head, corner_radius=8, fg_color="transparent")
        title_row.pack(fill="x", padx=10, pady=(10, 4))
        logo = logo_image(56)
        if logo is not None:
            self.logo_image = ctk.CTkImage(light_image=logo, dark_image=logo,
                                          size=(logo.width, logo.height))
            ctk.CTkLabel(title_row, image=self.logo_image).pack(side="left")
        ctk.CTkLabel(title_row, text=f"{APP_NAME} {APP_VERSION} — установка",
                     font=ctk.CTkFont(size=18, weight="bold")).pack(side="left", padx=10)
        ctk.CTkLabel(head, text="Программа будет установлена в выбранную папку вместе с "
                                "настройками, историей и папкой для скачивания.",
                     font=ctk.CTkFont(size=12), wraplength=510, justify="left").pack(padx=10, pady=(0, 10))

        row = ctk.CTkFrame(head, corner_radius=8)
        row.pack(fill="both", padx=10, pady=6)
        self.path_entry = ctk.CTkEntry(row, width=260)
        self.path_entry.insert(0, display_install_path(None))
        self.path_entry.pack(side="left", padx=6, pady=8)
        ctk.CTkButton(row, text="Обзор…", width=90, command=self.browse).pack(side="left", padx=4, pady=8)
        ctk.CTkButton(row, text="По умолчанию", width=130,
                      command=lambda: self.path_entry.delete(0, "end") or
                      self.path_entry.insert(0, display_install_path(None))).pack(side="left", padx=4, pady=8)

        self.hint = ctk.CTkLabel(head, text="", font=ctk.CTkFont(size=11),
                                 wraplength=510, justify="left")
        self.hint.pack(padx=10, pady=(0, 6))
        self.path_entry.bind("KeyRelease", self.refresh_hint)
        self.refresh_hint()

        ctk.CTkLabel(head, text=system_requirements(), font=ctk.CTkFont(size=11),
                     wraplength=510, justify="left").pack(padx=10, pady=(0, 8))
        ctk.CTkLabel(head, text=SHORT_NOTICE, font=ctk.CTkFont(size=10),
                     wraplength=510, justify="left").pack(padx=10, pady=(0, 8))

        self.status = ctk.CTkLabel(head, text="", font=ctk.CTkFont(size=11))
        self.status.pack(padx=10, pady=(0, 4))
        self.progress = ctk.CTkProgressBar(head, width=420)
        self.progress.set(0)
        self.progress.pack(padx=10, pady=(0, 10))

        self.install_btn = ctk.CTkButton(head, text="Установить", width=200, command=self.start)
        self.install_btn.pack(padx=10, pady=(4, 6))
        self.launch_btn = ctk.CTkButton(head, text="Запустить программу", width=200,
                                        state="disabled", command=self.launch)
        self.launch_btn.pack(padx=10, pady=(0, 6))

        src = "рядом с установщиком" if self.source else "с GitHub (нужен интернет)"
        ctk.CTkLabel(head, text=f"Источник программы: {src}",
                     font=ctk.CTkFont(size=10)).pack(padx=10, pady=(0, 10))

    def browse(self) -> None:
        from tkinter import filedialog
        chosen = filedialog.askdirectory(initialdir=default_install_dir(), title="Выбор папки установки")
        if chosen:
            self.path_entry.delete(0, "end")
            self.path_entry.insert(0, chosen)
            self.refresh_hint()

    def refresh_hint(self, *_event) -> None:
        path = normalize_install_path(self.path_entry.get() or None)
        self.hint.configure(text=f"Будет установлено в: {display_install_path(str(path))}")

    def fetch_exe(self) -> Path | None:
        if self.source:
            return self.source
        tmp = Path(os.environ.get("TEMP", ".")) / "vsk-setup-download.exe"
        try:
            self.status.configure(text="Скачиваю программу с GitHub…")
            with urllib.request.urlopen(RELEASE_URL, timeout=60) as response, tmp.open("wb") as handle:
                total = int(response.headers.get("Content-Length") or 0)
                done = 0
                while True:
                    part = response.read(1024 * 256)
                    if not part:
                        break
                    handle.write(part)
                    done += len(part)
                    if total:
                        self.root.after(0, lambda value=done / total: self.progress.set(min(1.0, value)))
                    self.root.after(0, lambda size=done: self.status.configure(
                        text=f"Скачено: {size / 1048576:.1f} МБ"))
                self.root.after(0, lambda: self.progress.set(1.0))
            if tmp.stat().st_size > 5_000_000:
                return tmp
        except Exception as exc:
            self.status.configure(text=f"Не удалось скачать: {exc}")
        return None

    def start(self) -> None:
        self.install_btn.configure(state="disabled")
        self.status.configure(text="Подготавливаю файлы…")

        def worker() -> None:
            exe = self.fetch_exe()
            if exe is None:
                self.root.after(0, lambda: self.status.configure(
                    text="Не удалось получить программу. Положите portable exe рядом с установщиком."))
                self.root.after(0, lambda: self.install_btn.configure(state="normal"))
                return
            ok, message, path = install(self.path_entry.get() or None, exe_source=exe)
            self.result = path if ok else None
            self.root.after(0, lambda: self.finish(ok, message, path))

        threading.Thread(target=worker, daemon=True).start()

    def finish(self, ok: bool, message: str, path: Path) -> None:
        self.status.configure(text=message)
        if ok:
            self.progress.set(1.0)
            self.launch_btn.configure(state="normal")
        else:
            self.install_btn.configure(state="normal")

    def launch(self) -> None:
        if self.result:
            exe = self.result / EXE_NAME
            if exe.is_file():
                import subprocess
                subprocess.Popen([str(exe)])
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def cli_install(target: str, exe_source: str | None) -> int:
    """Без окна: установить в указанную папку (удобно для скриптов и проверки)."""
    import subprocess

    exe = Path(exe_source) if exe_source else portable_next_to_me()
    if exe is None or not exe.is_file():
        exe = None
        print("Скачиваю программу с GitHub…")
        tmp = Path(os.environ.get("TEMP", ".")) / "vsk-setup-download.exe"
        try:
            with urllib.request.urlopen(RELEASE_URL, timeout=60) as response, tmp.open("wb") as handle:
                shutil.copyfileobj(response, handle)
            exe = tmp
        except Exception as exc:
            print(f"Не удалось скачать программу: {exc}")
            return 1

    ok, message, path = install(target, exe_source=exe)
    print(message)
    if ok:
        subprocess.Popen([str(path / EXE_NAME)])
        print(f"Запущено: {path / EXE_NAME}")
    return 0 if ok else 1


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=f"Установщик {APP_NAME} {APP_VERSION}")
    parser.add_argument("--install", help="Папка установки (без окна, для проверки и скриптов)")
    parser.add_argument("--source", help="Готовый exe, который нужно установить")
    args = parser.parse_args()

    if args.install:
        sys.exit(cli_install(args.install, args.source))
    Installer().run()
