"""Мелочи: понятные тексты ошибок, размеры, длительность, чистое имя файла."""

from __future__ import annotations


def needs_login(exc: Exception) -> bool:
    """Это ошибка «сайт требует вход», а не «сеть/ссылка битая»?

    Нужна, чтобы честно предлагать cookies и шаги экспорта только там, где они
    действительно помогут. Обычное публичное видео YouTube отдаёт без cookies.
    """
    text = str(exc).lower()
    markers = (
        "sign in to confirm",
        "please sign in",
        "login required",
        "requires authentication",
        "this video is only available",
        "members-only",
        "private video",
        "confirm your age",
        "confirm you’re not a bot",
        "confirm you're not a bot",
        "not a bot",
        "cookies",
        "account credentials",
        "age-restricted",
        "inappropriate for some users",
    )
    return any(marker in text for marker in markers)


def cookie_problem(exc: Exception) -> bool:
    """Ошибка именно из-за того, что cookies не удалось прочитать."""
    text = str(exc).lower()
    return (
        "failed to decrypt with dpapi" in text
        or "cookie database" in text
        or "cookies" in text and "could not" in text
    )


def friendly_error(exc: Exception) -> str:
    """Переводит технические ошибки yt-dlp в понятную подсказку."""
    text = str(exc)
    if "Failed to decrypt with DPAPI" in text:
        return (
            "Браузер не отдал cookies: Chrome, Edge и Vivaldi с версии 127 шифруют их так, "
            "что прочитать может только сам браузер — программа тут бессильна. "
            "Выйдет так: выбери списком «файл cookies.txt» и укажи файл, "
            "экспортированный расширением (два клика в браузере). "
            "Если у тебя Firefox — выбери его в списке, оттуда cookies читаются сразу."
        )
    if "unknown browser" in text.lower():
        return (
            "Этот браузер программа пока не умеет читать. Выбери Firefox или "
            "«файл cookies.txt» — так работает всегда."
        )
    if "Could not copy Chrome cookie database" in text or "cookie database" in text.lower():
        return (
            "Браузер открыт и держит файл cookies — прочитать его нельзя. "
            "Закрой браузер полностью (включая значок в трее) и повтори проверку "
            "либо используй файл cookies.txt."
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
    if needs_login(exc):
        return (
            "YouTube просит войти в аккаунт (возрастное или приватное видео, проверка "
            "«не робот»). Нажми в программе «Войти через cookies» — покажу, что сделать."
        )
    if "Requested format is not available" in text:
        return "Выбранного качества нет у этого видео — выбери другое после проверки."
    if "unavailable" in text.lower() or "is not available" in text.lower() or "removed by the uploader" in text.lower():
        return "Видео недоступно: удалено, скрыто автором или ссылка неверна."
    if "No video formats found" in text or "login" in text.lower():
        return "Сайт не отдаёт видео: нужна авторизация (cookies) или ссылка закрыта для региона."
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
