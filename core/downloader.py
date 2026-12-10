"""Скачивание: класс Downloader с учётом готовности и склейки."""

from __future__ import annotations

import re
import threading
import time
from pathlib import Path

import yt_dlp

from .config import NET_RETRIES, NET_TIMEOUT, cookie_opts, find_ffmpeg, require_ffmpeg
from .utils import human_size, sanitize


class PauseRequested(Exception):
    """Внутренний сигнал: пользователь нажал «Пауза»."""


class Downloader:
    def __init__(self, out_dir: str, fmt: str, audio_only: bool, container: str,
                 playlist: bool, source: str, cookie_file: str, log, progress,
                 ready=None, merge=None, total_items: int = 1, expected_bytes: int = 0,
                 ratelimit_kb: int = 0, quality_tag: str = "", video_id: str = ""):
        self.out_dir = out_dir
        self.fmt = fmt
        self.audio_only = audio_only
        self.container = container
        self.playlist = playlist
        self.source = source
        self.cookie_file = cookie_file
        self.log = log
        self.progress = progress
        self.ready = ready or (lambda percent, text: None)
        self.merge = merge or (lambda state, text: None)
        self.cancel = threading.Event()
        self.pause = threading.Event()
        # Ограничение входящего трафика в КБ/с (0 — не ограничивать)
        self.ratelimit_kb = max(0, int(ratelimit_kb or 0))

        # Учёт готовности: сколько уже реально скачано из ожидаемого.
        self.total_items = max(1, int(total_items))
        self.expected_bytes = max(0, int(expected_bytes))
        self.done_items = 0
        self.done_streams = set()
        self.streams = {}  # имя потока → [скачано байт, всего байт]
        self.items = {}    # имя видео → список потоков этого видео
        self.merging = False
        self.merge_done = False
        self.seen_files = set()      # имена файлов, которые качались (для чистки .part)
        self.resumed = False         # удалось ли продолжить с того же места
        # нужны ли вообще постобработка (склейка или конвертация звука)
        self.needs_postprocess = audio_only or ("+" in fmt)
        # Метка качества в имени файла: «1080p», «720p», «звук». Без неё разные
        # разрешения одного видео записывались бы поверх друг друга.
        self.quality_tag = (quality_tag or "").strip()
        self.video_id = video_id or ""

    def _outtmpl(self) -> str:
        """Имя файла качества: разные разрешения одного видео — разные файлы.

        Без метки «1080p»/«720p» качание второго разрешения записывалось поверх
        первого, и пользователь терял уже скачанный файл.
        """
        plain = str(Path(self.out_dir) / "%(title)s [%(id)s].%(ext)s")
        if not self.quality_tag:
            return plain
        tagged = str(Path(self.out_dir) / f"%(title)s [%(id)s] {self.quality_tag}.%(ext)s")
        if self.video_id:
            marker = f"[{self.video_id}]"
            for candidate in Path(self.out_dir).iterdir():
                if marker not in candidate.name or candidate.name.endswith(".part"):
                    continue
                if self.quality_tag in candidate.name:
                    return tagged  # такой экземпляр уже качали — пишем в него же
                try:
                    size = candidate.stat().st_size
                except Exception:
                    continue
                # файл этого видео без метки и примерно того же размера — то же качество
                if self.expected_bytes and abs(size - self.expected_bytes) <= max(
                    self.expected_bytes * 0.03, 1_048_576
                ):
                    return plain
        return tagged

    def snapshot(self) -> tuple[float, int, int]:
        """(процент, скачано байт, всего байт) — для общего трекера очереди."""
        done = sum(value[0] for value in self.streams.values())
        known = sum(value[1] for value in self.streams.values())
        total = max(self.expected_bytes, known)
        if not total:
            return 0.0, done, 0
        percent = min(100.0, done / total * 100)
        if percent >= 100.0 and self.needs_postprocess and not self.merge_done:
            percent = 99.0
        return percent, done, total

    def _cleanup_partials(self) -> None:
        """Удаляет недокачанные куски (.part, .ytdl), если скачивание отменили."""
        removed = 0
        out = Path(self.out_dir)
        if not out.is_dir():
            return
        for name in list(self.seen_files):
            for candidate in out.iterdir():
                if not candidate.name.startswith(name):
                    continue
                if candidate.name.endswith(".part") or candidate.name.endswith(".ytdl"):
                    try:
                        candidate.unlink()
                        removed += 1
                    except Exception:
                        pass
        if removed:
            self.log(f"Отмена: удалил недокачанные файлы ({removed}).")

    @staticmethod
    def _base_name(filename: str) -> str:
        """Ключ видео из имени: 'Название [id].fdash_webm-2.webm' → 'id'."""
        ids = re.findall(r"\[([^\]]+)\]", filename or "")
        return ids[-1] if ids else (filename or "")

    def _item_fraction(self, base: str) -> float:
        """Доля скачанного внутри одного видео по всем его потокам."""
        names = self.items.get(base) or []
        done = sum(self.streams[n][0] for n in names)
        total = sum(self.streams[n][1] for n in names)
        return min(1.0, done / total) if total else 0.0

    def _report_ready(self) -> None:
        """Зелёный трекер: готовность по байтам, чтобы было видно, сколько ещё качать."""
        done_items = min(self.done_items, self.total_items)
        done_bytes = sum(done for done, _ in self.streams.values())
        known_total = sum(total for _, total in self.streams.values())

        if self.total_items == 1:
            total = max(self.expected_bytes, known_total)
            if total:
                percent = min(100.0, done_bytes / total * 100)
                # 100 % показываем только когда файл действительно собран
                if percent >= 100.0 and self.needs_postprocess and not self.merge_done:
                    percent = 99.0
                    self.ready(percent, f"Готово {human_size(done_bytes)} из {human_size(total)} · собираю файл")
                else:
                    self.ready(percent, f"Готово {human_size(done_bytes)} из {human_size(total)}")
            else:
                self.ready(0.0, f"Скачиваю: {human_size(done_bytes)}")
        else:
            fraction = sum(self._item_fraction(base) for base in self.items)
            percent = min(100.0, fraction / self.total_items * 100)
            tail = f" · {human_size(done_bytes)}" if done_bytes else ""
            self.ready(percent, f"Готово {done_items} из {self.total_items}{tail}")

    def _hook(self, d: dict) -> None:
        if self.cancel.is_set():
            raise yt_dlp.DownloadError("Скачивание отменено пользователем")
        if self.pause.is_set():
            raise PauseRequested("Скачивание приостановлено пользователем")
        status = d.get("status")
        if status == "downloading":
            stream_name = d.get("filename") or ""
            if stream_name:
                self.seen_files.add(stream_name)
            total = d.get("total_file_size") or d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes") or 0
            speed = d.get("speed") or 0
            stream_name = d.get("filename") or ""
            base = self._base_name(stream_name)
            stream = self.streams.setdefault(stream_name, [0, 0])
            stream[0] = max(stream[0], done)
            if total:
                stream[1] = max(stream[1], total)
            item_streams = self.items.setdefault(base, [])
            if stream_name not in item_streams:
                item_streams.append(stream_name)
            info = d.get("info_dict") or {}
            vcodec = (info.get("vcodec") or d.get("vcodec") or "none") != "none"
            acodec = (info.get("acodec") or d.get("acodec") or "none") != "none"
            kind = "видео+звук" if vcodec and acodec else "видео" if vcodec else "звук"
            fragments = d.get("fragment_count")
            if total:
                self.progress(
                    done / total * 100,
                    f"{kind}: {human_size(done)} из {human_size(total)} · {speed / 1024 / 1024:.1f} МБ/с",
                )
            elif fragments:
                index = d.get("fragment_index") or 0
                self.progress(min(100.0, index / fragments * 100), f"{kind}: фрагмент {index} из {fragments} · {human_size(done)}")
            else:
                self.progress(0, f"{kind}: {human_size(done)} получено")
            self._report_ready()
        elif status == "finished":
            base = self._base_name(d.get("filename") or "")
            stream_name = d.get("filename") or ""
            stream = self.streams.setdefault(stream_name, [0, 0])
            stream[0] = max(stream[0], d.get("downloaded_bytes") or 0)
            if stream[1]:
                stream[0] = stream[1]
            item_streams = self.items.setdefault(base, [])
            if stream_name not in item_streams:
                item_streams.append(stream_name)
            if base and base not in self.done_streams:
                self.done_streams.add(base)
                self.done_items += 1
            self._report_ready()
            if self.needs_postprocess:
                self.progress(100, "Поток скачан, ffmpeg склеивает видео и звук…")
            else:
                self.progress(100, "Файл скачан")

    def _postprocessor_hook(self, d: dict) -> None:
        """Показывает склейку видео и звук, чтобы пользователь не открыл файл раньше времени."""
        key = (d.get("postprocessor") or "").lower()
        name = (d.get("info_dict") or {}).get("title") or ""
        status = d.get("status")
        if "merg" in key:
            if status == "started":
                self.merging = True
                self.merge("start", "Склеиваю видео и звук (ffmpeg)… файл ещё не готов — не открывай его")
                self.log("Склейка видео и звука: ffmpeg работает…")
            elif status == "finished":
                self.merging = False
                self.merge_done = True
                self.merge("done", f"Файл собран: {name or 'видео'}")
                self.progress(100, "Файл собран и готов к просмотру")
                self.log("Склейка завершена — файл готов к просмотру.")
                self._report_ready()
        elif "audio" in key:
            if status == "started":
                self.merge("start", "Преобразую звук в mp3…")
                self.log("Преобразование в mp3…")
            elif status == "finished":
                self.merge_done = True
                self.merge("done", "mp3 готов")
                self.progress(100, "mp3 готов")
                self.log("mp3 готов.")
                self._report_ready()

    def run(self, url: str) -> str | None:
        """Качает, умеет останавливаться на паузе и продолжаться с того же места."""
        tried_fresh = False
        while True:
            try:
                return self._download_once(url)
            except PauseRequested:
                if self.cancel.is_set():
                    self._cleanup_partials()
                    return None
                self.log("Пауза: качание остановлено. Уже скачанное остаётся в файле — нажми «Возобновить».")
                while self.pause.is_set():
                    if self.cancel.is_set():
                        self._cleanup_partials()
                        return None
                    time.sleep(0.4)
                self.log("Возобновляю — продолжаю с того же места…")
                self.resumed = True
            except Exception as exc:
                if self.cancel.is_set():
                    self._cleanup_partials()
                    raise
                # если продолжение не удалось — один раз пробуем качать заново
                if self.resumed and not tried_fresh:
                    tried_fresh = True
                    self.resumed = False
                    self.log(f"Продолжить не получилось ({exc}). Качаю файл заново с начала.")
                    self._cleanup_partials()
                    continue
                raise

    def _download_once(self, url: str) -> str | None:
        ffmpeg = find_ffmpeg()
        fmt = "bestaudio/best" if self.audio_only else self.fmt
        # Склейка или mp3 обязательны: без ffmpeg файл получился бы без звука.
        if self.needs_postprocess:
            ffmpeg = require_ffmpeg()
        elif not ffmpeg:
            self.log("ffmpeg не найден: доступны только форматы, где видео и звук уже вместе.")

        opts = {
            "format": fmt,
            "outtmpl": self._outtmpl(),
            "progress_hooks": [self._hook],
            "postprocessor_hooks": [self._postprocessor_hook],
            "noplaylist": not self.playlist,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "overwrites": True,
            "timeout": NET_TIMEOUT,
            "retries": NET_RETRIES,
            **cookie_opts(self.source, self.cookie_file),
        }
        if self.ratelimit_kb > 0:
            # yt-dlp ограничивает скорость в байтах/с
            opts["ratelimit"] = self.ratelimit_kb * 1000
        if ffmpeg:
            opts["ffmpeg_location"] = ffmpeg
            if self.audio_only:
                opts["postprocessors"] = [
                    {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
                ]
            else:
                opts["merge_output_format"] = self.container

        Path(self.out_dir).mkdir(parents=True, exist_ok=True)
        started_at = time.time()

        info = None
        for check_cert in (True, False):
            opts["check_certificate"] = check_cert
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                break
            except yt_dlp.DownloadError as exc:
                if "CERTIFICATE_VERIFY_FAILED" in str(exc) and check_cert:
                    self.log("Проверка SSL-сертификата не прошла — повторяю без проверки.")
                    continue
                raise

        if info is None:
            return None

        paths = []
        for entry in self.iter_download_entries(info):
            for rd in entry.get("requested_downloads") or []:
                fp = rd.get("filepath")
                if fp and Path(fp).is_file():
                    paths.append(fp)
        if paths:
            return max(paths, key=lambda p: Path(p).stat().st_size)

        video_id = info.get("id") or ""
        ext = "mp3" if self.audio_only and ffmpeg else (info.get("ext") or "mp4")
        tag = f" {self.quality_tag}" if self.quality_tag else ""
        target = Path(self.out_dir) / f"{sanitize(info.get('title') or 'видео')} [{video_id}]{tag}.{ext}"
        if target.is_file():
            return str(target)

        candidates = [
            p for p in Path(self.out_dir).iterdir()
            if p.suffix.lower() in (".mp4", ".mkv", ".mp3", ".webm")
            and p.stat().st_mtime >= started_at - 5
        ]
        if candidates:
            return str(max(candidates, key=lambda p: p.stat().st_mtime))
        return None

    @staticmethod
    def iter_download_entries(info: dict):
        """Для плейлиста — по каждому видео, иначе — один элемент."""
        if info.get("_type") == "playlist":
            for entry in info.get("entries") or []:
                if entry:
                    yield entry
        else:
            yield info
