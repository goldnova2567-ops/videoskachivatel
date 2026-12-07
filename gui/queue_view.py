"""Очередь ссылок: несколько ссылок качаются одна за другой в лучшем качестве."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import customtkinter as ctk

from core.config import QUALITY_FORMATS, default_out_dir, load_config
from core.downloader import Downloader
from core.history import add_record
from core.legal import is_accepted
from core.palette import theme_palette
from core.probe import load_thumbnail, probe, quality_options
from gui.dialogs import ensure_window_visible, make_dialog, set_titlebar_color
from core.utils import friendly_error, human_duration, human_size


def parse_links(text: str) -> list[str]:
    """Ссылки из текста: одна на строке. Пустые строки и мусор пропускаются, дубликаты убираются."""
    result: list[str] = []
    seen = set()
    for line in (text or "").splitlines():
        line = line.strip().strip('"').strip(",;")
        if not line:
            continue
        if "://" in line:
            link = line
        elif line.startswith(("vk.com", "youtu", "www.", "rutube", "ok.ru", "vimeo")):
            link = "https://" + line
        else:
            continue
        if link not in seen:
            seen.add(link)
            result.append(link)
    return result


class QueueMixin:
    """Всё, что касается очереди ссылок (включается галочкой в настройках)."""

    def init_queue(self) -> None:
        self.queue: list[dict] = []
        self.queue_active = False
        self.queue_running = False
        self.queue_stop = threading.Event()
        self.queue_defaults: dict = {}
        self.queue_paste_window = None
        # одна пауза на всё приложение: и для одиночного качания, и для очереди
        self.pause_event = threading.Event()

    # --- переключение формы

    def show_queue_view(self) -> None:
        self.queue_active = True
        self.preview_view.pack_forget()
        self.queue_view.pack(fill="both", expand=True)
        self.render_queue()

    def show_normal_view(self) -> None:
        self.queue_active = False
        self.queue_view.pack_forget()
        self.preview_view.pack(fill="both", expand=True)

    # --- содержимое очереди

    def render_queue(self) -> None:
        for widget in self.queue_view.winfo_children():
            widget.destroy()
        palette = theme_palette(self.theme)

        header = ctk.CTkFrame(self.queue_view, corner_radius=8, fg_color=palette["deep"],
                              height=self.s(46))
        header.pack(fill="x", padx=8, pady=(8, 6))
        header.pack_propagate(False)
        total, done, items_ready, items_total = self.queue_summary()
        ctk.CTkLabel(
            header,
            text=f"Очередь: {len(self.queue)} ссылок · {items_ready} готово"
                 if self.queue else "Очередь пуста",
            font=self.font(12, True),
            text_color=palette["text"],
        ).pack(side="left", padx=8)
        if self.queue:
            ctk.CTkLabel(header, text=human_size(done) + " из " + human_size(total) + " уже скачано",
                         font=self.font(10), text_color=palette["muted"]).pack(side="left", padx=6)
        if self.queue and not self.queue_running:
            ctk.CTkButton(header, text="▶ Запустить очередь", width=self.s(150), height=self.s(30),
                          corner_radius=8, fg_color=palette["accent"], hover_color=palette["accent_soft"],
                          text_color="#ffffff", font=self.font(11, True),
                          command=self.start_queue).pack(side="right", padx=8)

        if not self.queue:
            ctk.CTkLabel(self.queue_view, text="Добавь ссылку и нажми «＋» — ссылки будут качаться по очереди.",
                         font=self.font(11), text_color=palette["muted"]).pack(padx=10, pady=10)
            return

        self.queue_list = ctk.CTkScrollableFrame(self.queue_view, fg_color=palette["inner"], corner_radius=8)
        self.queue_list.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        for item in self.queue_display_order():
            row = ctk.CTkFrame(self.queue_list, corner_radius=8, fg_color=palette["deep"])
            row.pack(fill="x", padx=6, pady=6)

            thumb = ctk.CTkLabel(row, text="🎬", font=self.font(16), text_color=palette["muted"])
            thumb.pack(side="left", padx=(8, 6), pady=6)

            middle = ctk.CTkFrame(row, fg_color="transparent")
            middle.pack(side="left", fill="x", expand=True, pady=6)

            title = ctk.CTkLabel(middle, text=item["title"], font=self.font(11, True),
                                 text_color=palette["text"], justify="left", wraplength=self.s(380))
            title.pack(fill="x")
            line = ctk.CTkLabel(middle, text=item["status_text"], font=self.font(9),
                                text_color=palette["muted"], justify="left", wraplength=self.s(380))
            line.pack(fill="x")
            bar = ctk.CTkProgressBar(middle, height=self.s(10), corner_radius=6,
                                     fg_color=palette["inner"], progress_color=palette["green"])
            bar.set(item.get("percent", 0) / 100)
            bar.pack(fill="x", pady=(4, 0))

            right = ctk.CTkFrame(row, fg_color="transparent")
            right.pack(side="right", padx=6)
            quality = ctk.CTkLabel(right, text=item["label"], font=self.font(10),
                                   text_color=palette["muted"], justify="right")
            quality.pack()
            if item["status"] != "качается":
                ctk.CTkButton(right, text="✕", width=self.s(30), height=self.s(26), corner_radius=8,
                              fg_color=palette["idle"], hover_color=palette["accent_soft"],
                              text_color=palette["text"], font=self.font(10),
                              command=lambda it=item: self.remove_item(it)).pack(pady=(4, 0))

            item["widgets"] = {"thumb": thumb, "title": title, "line": line, "bar": bar, "quality": quality}
            self.paint_row(item)

        self.update_queue_tracker()

    def paint_row(self, item: dict) -> None:
        widgets = item.get("widgets") or {}
        if not widgets:
            return
        palette = theme_palette(self.theme)
        title = widgets.get("title")
        if title is not None and title.winfo_exists():
            title.configure(text=item["title"])
        line = widgets.get("line")
        if line is not None and line.winfo_exists():
            line.configure(text=item["status_text"])
        bar = widgets.get("bar")
        if bar is not None and bar.winfo_exists():
            value = max(0.0, min(1.0, item.get("percent", 0) / 100))
            bar.set(value)
        quality = widgets.get("quality")
        if quality is not None and quality.winfo_exists():
            quality.configure(text=item["label"])
        thumb = widgets.get("thumb")
        if thumb is not None and thumb.winfo_exists() and item.get("thumb_image"):
            thumb.configure(image=item["thumb_image"])

    def set_item_text(self, item: dict, text: str, percent: float | None = None) -> None:
        item["status_text"] = text
        if percent is not None:
            item["percent"] = percent
        self.paint_row(item)

    # --- добавление

    def add_from_field(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            self.set_status("Вставь ссылку в поле и нажми «＋»")
            return
        self.add_links([url])

    def add_links(self, links: list[str]) -> None:
        added = 0
        for url in links:
            if any(item["url"] == url for item in self.queue):
                continue
            item = {
                "url": url,
                "id": "",
                "title": url,
                "label": "проверяю…",
                "fmt": QUALITY_FORMATS["max"],
                "bytes": None,  # оценка размера: None, пока ссылку не проверили
                "height": 0,
                "duration": 0,
                "status": "проверяю",
                "status_text": "ссылка проверяется",
                "percent": 0.0,
                "done": 0,
                "total": 0,
                "path": "",
                "thumb": None,
                "thumb_image": None,
                "widgets": None,
                "audio": bool(self.audio_only.get()),
                "playlist": bool(self.all_playlist.get()),
            }
            self.queue.append(item)
            added += 1
        if not added:
            self.set_status("Все эти ссылки уже в очереди")
            return
        self.show_queue_view()
        self.set_status(f"Добавил в очередь: {added} ссылка(ок) — проверяю")
        threading.Thread(target=self._probe_items, args=(links,), daemon=True).start()

    def _probe_items(self, links: list[str]) -> None:
        source = self.cookies_var.get()
        cookie_file = self.cookie_file
        for url in links:
            item = next((i for i in self.queue if i["url"] == url), None)
            if item is None:
                continue
            try:
                info = probe(url, source, cookie_file, item["playlist"])
                options = quality_options(info, self.ffmpeg)
                best = options[0] if options else {"label": "максимальное", "fmt": QUALITY_FORMATS["max"],
                                                  "bytes": 0, "height": 0}
                item["id"] = info.get("id") or ""
                item["title"] = info.get("title") or url
                item["duration"] = info.get("duration") or 0
                item["label"] = best["label"]
                item["fmt"] = "bestaudio/best" if item["audio"] else best["fmt"]
                item["bytes"] = int(best.get("bytes") or 0) or None
                if item["audio"]:
                    audios = [f for f in info.get("formats") or []
                              if (f.get("vcodec") or "none") == "none"
                              and (f.get("acodec") or "none") != "none"]
                    sizes = [int(f.get("filesize") or f.get("filesize_approx") or 0) for f in audios]
                    item["bytes"] = max(sizes) or None
                item["height"] = int(best.get("height") or 0)
                item["count"] = int(info.get("count") or 1)
                item["status"] = "ожидает"
                item["status_text"] = "ожидает своей очереди"
                thumb = load_thumbnail(info.get("thumbnail") or "", info.get("id") or item["title"])
                if thumb:
                    try:
                        from PIL import Image

                        image = Image.open(thumb)
                        image.thumbnail((self.s(120), self.s(75)))
                        item["thumb_image"] = ctk.CTkImage(light_image=image, dark_image=image, size=image.size)
                    except Exception:
                        pass
            except Exception as exc:
                item["status"] = "ошибка"
                item["label"] = "не проверил"
                item["status_text"] = friendly_error(exc)[:120]
            # виджетам можно менять только в основном потоке
            self.jobs.put(("queue_repaint", item))
        # качание стартует сразу: ссылки идут одна за другой
        self.jobs.put(("queue_start", None))

    def remove_item(self, item: dict) -> None:
        if item in self.queue:
            self.queue.remove(item)
            self.render_queue()
            self.set_status("Убрал ссылку из очереди")

    def clear_queue(self) -> int:
        """Полностью очищает очередь (после «Отменить»): список, строки и общий трекер.

        Уже скачанные файлы остаются на диске и в журнале — пустеет только список,
        поэтому новые ссылки можно вставлять заново без «дубликатов».
        """
        cleared = len(self.queue)
        self.queue = []
        self.queue_running = False
        self.queue_list = None
        if getattr(self, "queue_active", False):
            self.render_queue()
        self.ready_value = 0.0
        if hasattr(self, "ready_bar"):
            self.ready_bar.set(0)
        if hasattr(self, "ready_label"):
            self.ready_label.configure(text="Готовность: 0 из 1")
        if hasattr(self, "speed_label"):
            self.speed_label.configure(text="Файл не начат")
        return cleared

    # --- качание

    # --- порядок: маленькие качаются раньше

    def _pending_by_size(self) -> list[dict]:
        """Ожидающие ссылки: от самых маленьких по байтам; неизвестный размер — в конце."""
        big = 10 ** 18
        pending = [(idx, item) for idx, item in enumerate(self.queue)
                   if item.get("status") == "ожидает"]
        pending.sort(key=lambda pair: (int(pair[1].get("bytes") or 0) or big, pair[0]))
        return [item for _, item in pending]

    def next_pending_item(self) -> dict | None:
        pending = self._pending_by_size()
        return pending[0] if pending else None

    def queue_display_order(self) -> list[dict]:
        active = [i for i in self.queue if i["status"] == "качается"]
        pending = self._pending_by_size()
        checking = [i for i in self.queue if i["status"] == "проверяю"]
        rest = [i for i in self.queue if i["status"] not in ("качается", "ожидает", "проверяю")]
        return active + pending + checking + rest

    def queue_summary(self) -> tuple[int, int, int, int]:
        """(всего байт, скачано байт, готово ссылок, всего ссылок)."""
        total = 0
        done = 0
        ready = 0
        for item in self.queue:
            expected = int(item.get("total") or item.get("bytes") or 0)
            total += expected
            done += int(item.get("done") or 0)
            if item["status"] == "готово":
                ready += 1
        return total, done, ready, len(self.queue)

    def update_queue_tracker(self) -> None:
        total, done, ready, count = self.queue_summary()
        if not count:
            return
        percent = (done / total * 100) if total else 0.0
        if total:
            text = f"Очередь: {ready} из {count} готово · {human_size(done)} из {human_size(total)}"
        else:
            text = f"Очередь: {ready} из {count} готово"
        self.ready_value = percent / 100
        self.ready_bar.set(self.ready_value)
        self.ready_label.configure(text=text)

    def start_queue(self) -> None:
        if self.queue_running:
            return
        if not is_accepted():
            self.set_status("Сначала прими правовую информацию: кнопка «⚖ Права» в шапке")
            self.ensure_legal_notice()
            return
        pending = [item for item in self.queue if item["status"] == "ожидает"]
        if not pending:
            self.set_status("В очереди нет ссылок, готовых к качанию")
            return
        # значения tk-виджетов читаем здесь, в основном потоке — рабочий поток их не трогает
        self.queue_defaults = {
            "out_dir": self.out_var.get().strip() or default_out_dir(),
            "source": self.cookies_var.get(),
            "cookie_file": self.cookie_file,
        }
        self.queue_running = True
        self.queue_stop.clear()
        self.download_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.pause_btn.configure(state="normal", text="Пауза")
        threading.Thread(target=self._queue_worker, daemon=True).start()

    def _make_downloader(self, item: dict) -> Downloader:
        defaults = getattr(self, "queue_defaults", {})
        out_dir = defaults.get("out_dir") or default_out_dir()
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        source = defaults.get("source", "не нужны")
        cookie_file = defaults.get("cookie_file", "")
        tag = "звук" if item["audio"] else (f"{item['height']}p" if item.get("height") else "max")
        holder: list[Downloader] = []

        def on_ready(percent: float, text: str) -> None:
            # читаем реальное число байт у качальщика, чтобы считать общий трекер
            if holder:
                _, done, total = holder[0].snapshot()
                item["done"] = done
                item["total"] = total
            self.jobs.put(("item_ready", item, percent))

        downloader = Downloader(
            out_dir,
            item["fmt"],
            bool(item["audio"]),
            "mp4",
            bool(item["playlist"]),
            source,
            cookie_file,
            lambda msg: self.jobs.put(("log", msg)),
            lambda percent, text: self.jobs.put(("progress", percent, text)),
            on_ready,
            lambda state, text: self.jobs.put(("merge", state, text)),
            total_items=int(item.get("count") or 1),
            expected_bytes=int(item.get("bytes") or 0),
            ratelimit_kb=self.current_speed_limit(),
            quality_tag=tag,
            video_id=item.get("id") or "",
        )
        holder.append(downloader)
        downloader.pause = self.pause_event
        return downloader

    def _queue_worker(self) -> None:
        try:
            while not self.queue_stop.is_set():
                item = self.next_pending_item()
                if item is None:
                    break
                while self.pause_event.is_set() and not self.queue_stop.is_set():
                    time.sleep(0.4)
                if self.queue_stop.is_set():
                    break
                item["status"] = "качается"
                item["status_text"] = "качается сейчас"
                self.jobs.put(("queue_repaint", item))
                self.jobs.put(("queue_reorder", None))
                downloader = self._make_downloader(item)
                self.downloader = downloader
                try:
                    path = downloader.run(item["url"])
                    if path:
                        item["status"] = "готово"
                        item["path"] = path
                        item["percent"] = 100.0
                        item["status_text"] = f"готово: {Path(path).name}"
                        self.record_queue_item(item, path)
                        self.jobs.put(("log", f"Готово: {path}"))
                    else:
                        item["status"] = "ошибка"
                        item["status_text"] = "качание не завершилось"
                except Exception as exc:
                    item["status"] = "ошибка"
                    item["status_text"] = friendly_error(exc)[:140]
                self.jobs.put(("queue_repaint", item))
                self.jobs.put(("queue_tracker", None))
                self.jobs.put(("queue_reorder", None))
        finally:
            self.queue_running = False
            self.jobs.put(("queue_done", None))

    def record_queue_item(self, item: dict, path: str) -> None:
        try:
            cfg = load_config()
            if not cfg.get("history_enabled", True):
                return
            file = Path(path)
            kind = "звук" if item["audio"] else ("плейлист" if item["playlist"] else "видео")
            add_record(item.get("title") or file.stem, item["url"], kind, str(file),
                       file.stat().st_size if file.is_file() else 0,
                       getattr(self, "queue_defaults", {}).get("source", ""))
        except Exception as exc:
            self.jobs.put(("log", f"В журнал скачиваний не записал: {exc}"))

    # --- окно пакетной вставки

    @staticmethod
    def _norm(text: str) -> str:
        """\r\n и \r -> \n, хвостовые пустые строки убираем."""
        return (text or "").replace("\r\n", "\n").replace("\r", "\n")

    def _clipboard_text(self) -> str:
        try:
            return self.root.clipboard_get()
        except Exception:
            return ""

    def _clean_lines(self, text: str) -> str:
        return "\n".join(line.strip() for line in self._norm(text).splitlines() if line.strip())

    def _paste_lines(self, box) -> None:
        chunk = self._clean_lines(self._clipboard_text())
        if not chunk:
            return
        current = self._norm(box.get("1.0", "end")).rstrip("\n")
        box.insert("end", ("\n" + chunk) if current else chunk)

    def open_queue_paste(self) -> None:
        palette = theme_palette(self.theme)
        window = make_dialog(self, "Вставить несколько ссылок", self.s(460), self.s(380))
        self.queue_paste_window = window

        ctk.CTkLabel(window, text="Ссылки в очередь", font=self.font(15, True),
                     text_color=palette["text"]).pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(window, text="Каждая ссылка — на своей строке. Качаться будут по очереди "
                                  "в лучшем доступном качестве.",
                     font=self.font(10), text_color=palette["muted"], justify="left",
                     wraplength=self.s(420)).pack(fill="x", padx=14)

        box = ctk.CTkTextbox(window, height=self.s(220), fg_color=palette["inner"],
                             text_color=palette["text"], font=("Segoe UI", max(10, int(11 * self.scale))))
        box.pack(fill="both", expand=True, padx=14, pady=8)
        box.insert("1.0", self._clean_lines(self._clipboard_text()))
        guard = {"ts": 0.0}

        def do_paste() -> None:
            now = time.time()
            if now - guard["ts"] < 0.5:
                return
            guard["ts"] = now
            self._paste_lines(box)

        self.enable_paste(box, do_paste)
        self.enable_select_all(box)

        ctk.CTkButton(window, text="Добавить в очередь", width=self.s(220), height=self.s(36),
                      corner_radius=10, fg_color=palette["accent"], hover_color=palette["accent_soft"],
                      text_color="#ffffff", font=self.font(12, True),
                      command=lambda: self._add_from_paste(window, box)).pack(fill="x", padx=14, pady=(0, 10))

    def _add_from_paste(self, window, box) -> None:
        links = parse_links(self._clean_lines(box.get("1.0", "end")))
        if not links:
            self.set_status("В окне не было ни одной ссылки")
            return
        self.add_links(links)
        window.destroy()
