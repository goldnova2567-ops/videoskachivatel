"""Мелочи: понятные тексты ошибок, размеры, длительность, чистое имя файла."""

from __future__ import annotations


def friendly_error(exc: Exception) -> str:
    """Переводит технические ошибки yt-dlp в понятную подсказку."""
    text = str(exc)
    if "Failed to decrypt with DPAPI" in text:
        return (
            "Браузер не отдал cookies: Windows не смог их расшифровать (для этого не хватает прав "
            "или профиль создан под другим пользователем/с защитой приложения). Возьми cookies "
            "другим способом: в браузере поставить расширение для экспорта cookies в файл "
            "cookies.txt и выбрать в программе «файл cookies.txt»."
        )
    if "Could not copy Chrome cookie database" in text or "cookie database" in text.lower():
        return (
            "Браузер открыт и держит файл cookies — прочитать его нельзя. "
            "Закрой Vivaldi/Chrome и повтори проверку либо используй файл cookies.txt."
        )
    if "getaddrinfo failed" in text or "Failed to resolve" in text or "Name or service not known" in text:
        return (
            "Компьютер не смог найти адрес сайта: домен не открывается (не работает DNS). "
            "Проверь интернет, отключи или включи VPN, попробуй другую сеть. "
            "В логе это видно как «getaddrinfo failed»."
        )
    if "Connection reset" in text or "Failed to establish a new connection" in text:
        return "Соединение с сайтом оборвалось: попробуй VPN или другую ссылку."
    if "CERTIFICATE_VERIFY_FAILED" in text:
        return "Проблема с SSL-сертификатом: сайт использует нестандартный сертификат."
    if "No video formats found" in text or "Please sign in" in text or "login" in text.lower():
        return "Сайт не отдаёт видео: нужна авторизация (cookies) или ссылка закрыта для региона."
    if "Requested format is not available" in text:
        return "Выбранного качества нет у этого видео — выбери другое после проверки."
    if "Postprocessing" in text or "ffmpeg" in text.lower() and "not found" in text.lower():
        return (
            "Не сработала склейка видео и звука (ffmpeg). Проверь папку «data\\ffmpeg» "
            "рядом с программой — внутри должен лежать ffmpeg.exe."
        )
    if "timeout" in text.lower() or "timed out" in text.lower():
        return "Сайт не ответил вовремя: проверь интернет, VPN или попробуй позже."
    return text[:300]


def human_size(n) -> str:
    if not n:
        return ""
    if n > 1024 * 1024:
        return f"{n / 1024 / 1024:.1f} МБ"
    return f"{n / 1024:.0f} КБ"


def human_duration(seconds) -> str:
    if not seconds:
        return ""
    minutes, secs = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def sanitize(name: str) -> str:
    for ch in '<>:"\\|?*':
        name = name.replace(ch, "_")
    return name[:120].strip() or "video"
