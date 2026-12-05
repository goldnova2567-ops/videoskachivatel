"""core/updater.py — обновление Видеоскачивателя с GitHub владельца.

Механизм (согласовано): скачиваем zip-архив репозитория, распаковываем во временную
папку (stage), заменяем только .py-файлы. НИЧЕГО из скачанного не запускается.
exe, data, Скачанное и Архив не трогаем.

Репозиторий релизов вшит в код (core/config.py, `GITHUB_REPO`). Ключ `github_repo`
в config.json остаётся только как запасной вариант — в интерфейсе его больше нет.

Сравнивается APP_VERSION с версией на GitHub: если на GitHub выше — обновляемся,
иначе говорим, что версия актуальная.

CLI:
    python -m core.updater --check
    python -m core.updater --check --repo owner/name
    python -m core.updater --check --repo owner/name --install
"""

from __future__ import annotations

import argparse
import compileall
import json
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

try:
    from core.config import APP_VERSION, DATA_DIR, GITHUB_REPO, append_log, load_config, app_root
except ImportError:  # запуск файла напрямую из папки core/
    from config import APP_VERSION, DATA_DIR, GITHUB_REPO, append_log, load_config, app_root

# ---------------------------------------------------------------- пределы
NET_TIMEOUT = 25                      # секунд на сетевой запрос
MAX_ZIP_SIZE = 20 * 1024 * 1024       # 20 МБ — архив больше не качаем
MAX_UNPACK_SIZE = 60 * 1024 * 1024    # 60 МБ распакованного — тоже отказ
CHUNK = 1024 * 1024
# User-Agent обязан быть ASCII: HTTP-заголовки кодируются в latin-1.
USER_AGENT = f"Videoskachivatel-{APP_VERSION}-updater"
API_HEADERS = {"Accept": "application/json", "User-Agent": USER_AGENT}


class UpdaterError(Exception):
    """Понятная человеку ошибка обновления (текст всегда на русском)."""


def _now_date() -> str:
    return time.strftime("%Y-%m-%d")


def _size_text(n_bytes: int) -> str:
    """Размер в удобном виде: 900 КБ или 12.5 МБ."""
    if n_bytes < 1024 * 1024:
        return f"{n_bytes / 1024:.0f} КБ"
    return f"{n_bytes / 1024 / 1024:.1f} МБ"


def _friendly_http(exc: Exception, url: str) -> UpdaterError:
    """Любую сетевую ошибку превращаем в понятный русский текст."""
    if isinstance(exc, urllib.error.HTTPError):
        code = exc.code
        if code == 404:
            return UpdaterError("Репозиторий не найден (404). Проверьте, выложен ли релиз на GitHub.")
        if code == 403:
            return UpdaterError("GitHub ограничил запросы (403). Подождите минутку и повторите.")
        if code in (500, 502, 503, 504):
            return UpdaterError(f"GitHub временно недоступен ({code}). Попробуйте позже.")
        return UpdaterError(f"GitHub ответил ошибкой {code}. Попробуйте позже.")
    if isinstance(exc, urllib.error.URLError):
        reason = str(getattr(exc, "reason", exc))
        if "timed out" in reason.lower() or "timeout" in reason.lower():
            return UpdaterError("Сайт GitHub не ответил: таймаут. Проверьте интернет и повторите.")
        return UpdaterError(f"Нет связи с GitHub: {reason}")
    return UpdaterError(f"Ошибка при обращении к GitHub: {exc}")


def _http_text(url: str, timeout: int = NET_TIMEOUT, headers: dict | None = None) -> str:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception as exc:
        raise _friendly_http(exc, url) from exc


def _http_json(url: str) -> object | None:
    """JSON из GitHub API. None — если такого endpoint нет (404), иначе UpdaterError."""
    req = urllib.request.Request(url, headers=API_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=NET_TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise _friendly_http(exc, url) from exc
    except Exception as exc:
        raise _friendly_http(exc, url) from exc


# ---------------------------------------------------------------- репозиторий
def parse_repo(text: str) -> tuple[str, str] | None:
    """"владелец/имя" (или полная ссылка github.com) → (owner, name). Иначе None."""
    if not text:
        return None
    text = str(text).strip()
    m = re.search(r"github\.com/([^/]+)/([^/]+)", text, re.IGNORECASE)
    if m:
        owner, name = m.group(1), m.group(2)
    else:
        parts = [p.strip() for p in text.split("/") if p.strip()]
        if len(parts) != 2:
            return None
        owner, name = parts
    name = re.sub(r"\.git$", "", name)
    if not owner or not name:
        return None
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", owner):
        return None
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", name):
        return None
    return (owner, name)


def repo_from_config() -> str:
    """Репозиторий релизов: вшитый GITHUB_REPO, если в config.json нет запасного ключа."""
    cfg = load_config()
    return str(cfg.get("github_repo", "") or "").strip() or GITHUB_REPO


def github_url() -> str:
    """Полная ссылка на репозиторий обновлений — для показа в интерфейсе."""
    parsed = parse_repo(repo_from_config())
    if not parsed:
        return GITHUB_URL
    return f"https://github.com/{parsed[0]}/{parsed[1]}"


def _repo_arg(repo) -> str:
    """Приводим репозиторий к "owner/name"; если не удалось — UpdaterError."""
    if isinstance(repo, (tuple, list)) and len(repo) == 2:
        return f"{repo[0]}/{repo[1]}"
    parsed = parse_repo(repo or "")
    if not parsed:
        raise UpdaterError("Репозиторий не указан или указан неправильно. Нужен вид: владелец/имя.")
    return f"{parsed[0]}/{parsed[1]}"


# ---------------------------------------------------------------- версии
def _version_tuple(text: str) -> tuple[int, ...]:
    """"v2.1.3" → (2, 1, 3). Пустое → (0, 0, 0). Хвост сравнивается как строка."""
    text = str(text or "").strip().lower().lstrip("v")
    nums = [int(n) for n in re.findall(r"\d+", text)]
    if not nums:
        return (0, 0, 0)
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums)


def _clean_tag(tag: str) -> str:
    tag = str(tag or "").strip()
    return tag.lstrip("vV") or tag


def _version_from_source(text: str) -> str | None:
    """Находит APP_VERSION = "..." в тексте (app.py или core/config.py)."""
    m = re.search(r'APP_VERSION\s*=\s*["\']([^"\']+)["\']', text)
    return m.group(1).strip() if m else None


def _remote_version(owner: str, name: str, branch: str) -> str | None:
    """Версия из кода на ветке: сначала app.py, потом core/config.py."""
    for path in ("app.py", "core/config.py"):
        try:
            raw = _http_text(f"https://raw.githubusercontent.com/{owner}/{name}/{branch}/{path}")
        except UpdaterError:
            continue
        version = _version_from_source(raw)
        if version:
            return version
    return None


def latest_version(repo) -> dict:
    """Версия владельца на GitHub.

    Порядок: теги → releases/latest → ветка main (APP_VERSION в raw app.py).
    Возвращает {"version": str, "tag": str|None, "url": str}.
    """
    repo_full = _repo_arg(repo)
    owner, name = repo_full.split("/")

    # 1) теги
    tags = _http_json(f"https://api.github.com/repos/{repo_full}/tags")
    if isinstance(tags, list) and tags:
        tag = str(tags[0].get("name") or "").strip()
        if tag:
            return {
                "version": _clean_tag(tag),
                "tag": tag,
                "url": f"https://github.com/{owner}/{name}/archive/refs/tags/{tag}.zip",
            }

    # 2) последний релиз
    release = _http_json(f"https://api.github.com/repos/{repo_full}/releases/latest")
    if isinstance(release, dict):
        tag = str(release.get("tag_name") or "").strip()
        url = str(release.get("zipball_url") or "").strip()
        if tag or url:
            return {
                "version": _clean_tag(tag) or _version_from_source(str(release.get("name", ""))) or "0",
                "tag": tag or None,
                "url": url or f"https://github.com/{owner}/{name}/archive/refs/tags/{tag}.zip",
            }

    # 3) ветка main (или master): берём APP_VERSION из исходников
    for branch in ("main", "master"):
        version = _remote_version(owner, name, branch)
        if version:
            return {
                "version": version,
                "tag": None,
                "url": f"https://github.com/{owner}/{name}/archive/refs/heads/{branch}.zip",
            }

    raise UpdaterError("Не удалось определить версию: в репозитории нет ни тегов, ни релизов, ни app.py.")


# ---------------------------------------------------------------- скачивание
def download_zip(url: str, dest_path) -> Path:
    """Скачивает zip по url. Отказ, если архив больше 20 МБ. Возвращает Path."""
    if not url:
        raise UpdaterError("Нет ссылки на архив.")
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    downloaded = 0
    try:
        with urllib.request.urlopen(req, timeout=NET_TIMEOUT) as resp:
            declared = resp.headers.get("Content-Length")
            if declared and declared.isdigit() and int(declared) > MAX_ZIP_SIZE:
                raise UpdaterError(
                    f"Архив слишком большой ({_size_text(int(declared))}). "
                    f"Обновление отменено: ограничение {_size_text(MAX_ZIP_SIZE)}."
                )
            with dest.open("wb") as fh:
                while True:
                    chunk = resp.read(CHUNK)
                    if not chunk:
                        break
                    downloaded += len(chunk)
                    if downloaded > MAX_ZIP_SIZE:
                        fh.close()
                        try:
                            dest.unlink()
                        except Exception:
                            pass
                        raise UpdaterError(
                            f"Архив больше {_size_text(MAX_ZIP_SIZE)} "
                            f"({_size_text(downloaded)}). Обновление отменено."
                        )
                    fh.write(chunk)
    except UpdaterError:
        raise
    except Exception as exc:
        raise _friendly_http(exc, url) from exc

    if downloaded == 0:
        raise UpdaterError("Скачан пустой файл — архив повреждён.")
    return dest


# ---------------------------------------------------------------- распаковка
def unpack_stage(zip_path, stage_dir) -> Path:
    """Распаковывает zip в stage_dir и возвращает папку, где есть app.py и core/ или gui/."""
    zip_path = Path(zip_path)
    stage = Path(stage_dir)
    if not zip_path.is_file():
        raise UpdaterError("Архив не найден — скачивание не завершилось.")

    try:
        with zipfile.ZipFile(zip_path) as zf:
            total = 0
            for info in zf.infolist():
                total += info.file_size
                if total > MAX_UNPACK_SIZE:
                    raise UpdaterError("Распакованный архив слишком большой. Обновление отменено.")
            names = zf.namelist()
            zf.extractall(stage)
    except UpdaterError:
        raise
    except zipfile.BadZipFile:
        raise UpdaterError("Файл не является zip-архивом. Обновление отменено.") from None
    except Exception as exc:
        raise UpdaterError(f"Не удалось распаковать архив: {exc}") from exc

    # защита от «выхода» за пределы папки
    for name in names:
        target = (stage / name).resolve()
        if not str(target).startswith(str(stage.resolve())):
            raise UpdaterError("Архив содержит небезопасные пути. Обновление отменено.")

    candidates = [p.parent for p in stage.rglob("app.py")]
    for parent in candidates:
        if (parent / "core").is_dir() or (parent / "gui").is_dir():
            return parent

    if candidates:
        raise UpdaterError("В архиве есть app.py, но нет папок core/ или gui/ — структура не подходит.")
    raise UpdaterError("В архиве не найден app.py — это не код Видеоскачивателя.")


# ---------------------------------------------------------------- установка
def _collect_py(stage: Path) -> list[tuple[Path, str]]:
    """Список (файл, относительный путь) только .py из app.py, core/ и gui/."""
    items: list[tuple[Path, str]] = []
    if (stage / "app.py").is_file():
        items.append((stage / "app.py", "app.py"))
    for pkg in ("core", "gui"):
        pkg_dir = stage / pkg
        if pkg_dir.is_dir():
            for f in sorted(pkg_dir.glob("*.py")):
                items.append((f, f"{pkg}/{f.name}"))
    return items


def install_from_stage(stage_dir, app_dir) -> tuple[bool, str]:
    """Заменяет app.py, core/*.py и gui/*.py. Предыдущие .py — в Архив\\<версия>-backup-<дата>\\код."""
    stage = Path(stage_dir)
    app = Path(app_dir)

    if not stage.is_dir():
        return (False, "Папка распаковки пуста — обновление не установлено.")
    if not (stage / "app.py").is_file():
        return (False, "В архиве нет app.py — структуру обновлять нельзя.")

    new_files = _collect_py(stage)
    if not new_files:
        return (False, "В архиве не найдено ни одного .py-файла — обновление отменено.")

    new_version = _version_from_source((stage / "app.py").read_text(encoding="utf-8", errors="replace"))
    if not new_version:
        cfg = stage / "core" / "config.py"
        if cfg.is_file():
            new_version = _version_from_source(cfg.read_text(encoding="utf-8", errors="replace"))

    # 1) резервная копия текущих .py
    backup_dir = app / "Архив" / f"{APP_VERSION}-backup-{_now_date()}" / "код"
    old_paths = []
    if (app / "app.py").is_file():
        old_paths.append(Path("app.py"))
    for pkg in ("core", "gui"):
        if (app / pkg).is_dir():
            for f in sorted((app / pkg).glob("*.py")):
                old_paths.append(Path(pkg) / f.name)

    copied = 0
    try:
        backup_dir.mkdir(parents=True, exist_ok=True)
        for rel in old_paths:
            old_file = app / rel
            target = backup_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(old_file, target)
            copied += 1
    except Exception as exc:
        return (False, f"Не удалось сделать резервную копию: {exc}")

    # 2) замена только .py
    try:
        for src, rel in new_files:
            dest = app / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
    except Exception as exc:
        return (False, f"Не удалось записать новые файлы: {exc}")

    # 3) проверка, что код компилируется
    try:
        ok = compileall.compile_file(str(app / "app.py"), quiet=1)
        for pkg in ("core", "gui"):
            if (app / pkg).is_dir():
                ok = ok and compileall.compile_dir(str(app / pkg), quiet=1, force=1)
    except Exception as exc:
        return (False, f"Проверка синтаксиса не пройдена: {exc}")

    if not ok:
        return (
            False,
            f"Новый код не компилируется. Резервная копия сохранена: {backup_dir}",
        )

    msg = (
        f"Обновление установлено: {APP_VERSION} -> {new_version or 'новая версия'}. "
        f"Резервная копия: {backup_dir} ({copied} файлов)."
    )
    return (True, msg)


# ---------------------------------------------------------------- публичные проверки
def check_update(repo=None) -> tuple[bool, str, str]:
    """(есть_новое, удалённая_версия, сообщение). Ничего не устанавливает."""
    try:
        repo_text = str(repo or repo_from_config() or GITHUB_REPO).strip()
        parsed = parse_repo(repo_text)
        if not parsed:
            return (False, "", f"Неправильно указан репозиторий: «{repo_text}». Нужен вид «владелец/имя».")
        info = latest_version(parsed)
        remote = info["version"]
        if _version_tuple(remote) > _version_tuple(APP_VERSION):
            return (True, remote, f"Есть новая версия {remote} (у вас {APP_VERSION}). Можно обновиться.")
        return (False, remote, f"Версия актуальная: у вас {APP_VERSION}, на GitHub {remote}.")
    except UpdaterError as exc:
        return (False, "", str(exc))
    except Exception as exc:
        return (False, "", f"Проверка обновления не удалась: {exc}")


def run_update(repo=None, app_dir=None) -> tuple[bool, str]:
    """Полная цепочка: проверка → скачивание zip → распаковка → установка. Ничего не запускает."""
    try:
        app_dir = Path(app_dir) if app_dir else app_root()
        if getattr(sys, "frozen", False):
            return update_exe(repo, app_dir)
        repo_text = str(repo or repo_from_config() or GITHUB_REPO).strip()
        parsed = parse_repo(repo_text)
        if not parsed:
            return (False, f"Неправильно указан репозиторий: «{repo_text}». Нужен вид «владелец/имя».")

        info = latest_version(parsed)
        remote = info["version"]
        if _version_tuple(remote) <= _version_tuple(APP_VERSION):
            return (False, f"Версия актуальная: у вас {APP_VERSION}, на GitHub {remote}.")

        tmp_dir = DATA_DIR / "_update"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        zip_path = tmp_dir / f"{parsed[1]}-{remote or 'latest'}.zip"
        stage_dir = tmp_dir / f"stage-{remote or 'latest'}-{_now_date()}"

        append_log(f"Обновление: проверяю {parsed[0]}/{parsed[1]}, версия {remote}")
        download_zip(info["url"], zip_path)
        stage = unpack_stage(zip_path, stage_dir)
        ok, msg = install_from_stage(stage, app_dir)
        if ok and getattr(sys, "frozen", False):
            msg += " Учтите: обновлён исходный код, exe нужно пересобрать."
        append_log(f"Обновление: {msg}")

        try:
            shutil.rmtree(stage_dir, ignore_errors=True)
            zip_path.unlink(missing_ok=True)
        except Exception:
            pass
        return (ok, msg)
    except UpdaterError as exc:
        return (False, str(exc))
    except Exception as exc:
        return (False, f"Обновление не удалось: {exc}")


# ---------------------------------------------------------------- exe (sys.frozen)
MAX_EXE_SIZE = 120 * 1024 * 1024  # 120 МБ — больший exe не качаем
MIN_EXE_SIZE = 5_000_000


def find_exe_release(repo) -> dict:
    """Ищет готовый exe: сначала assets последнего релиза, потом файл в теге/ветке.

    Из нескольких ассетов берём портабльный (`*-portable.exe`), а не установщик.
    """
    repo_full = _repo_arg(repo)
    owner, name = repo_full.split("/")
    urls = []

    release = _http_json(f"https://api.github.com/repos/{repo_full}/releases/latest")
    tag = ""
    if isinstance(release, dict):
        tag = str(release.get("tag_name") or "").strip()
        assets = [a for a in (release.get("assets") or []) if isinstance(a, dict)]
        exe_assets = [a for a in assets if str(a.get("name") or "").lower().endswith(".exe")]
        portable = [a for a in exe_assets if "portable" in str(a.get("name") or "").lower()]
        for asset in portable + exe_assets:
            urls.append(str(asset.get("browser_download_url") or ""))

    for where in (tag, "main", "master"):
        if not where:
            continue
        for sub in ("dist", "release", ""):
            urls.append(
                f"https://github.com/{owner}/{name}/raw/{where}/"
                + (f"{sub}/" if sub else "") + "Видеоскачиватель.exe"
            )

    urls = [u for u in urls if u]
    if not urls:
        raise UpdaterError("На GitHub нет готового exe-файла: выложи Видеоскачиватель.exe в релиз.")
    return {"version": _clean_tag(tag), "tag": tag or None, "urls": urls}


def download_exe(urls: list[str], dest_path) -> Path:
    """Скачивает exe и проверяет, что это настоящий Windows-файл (MZ + размер)."""
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_error = None
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=NET_TIMEOUT) as resp:
                declared = resp.headers.get("Content-Length")
                if declared and declared.isdigit() and int(declared) > MAX_EXE_SIZE:
                    raise UpdaterError(f"exe слишком большой ({_size_text(int(declared))}).")
                with dest.open("wb") as fh:
                    total = 0
                    while True:
                        chunk = resp.read(CHUNK)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > MAX_EXE_SIZE:
                            raise UpdaterError(f"exe больше {_size_text(MAX_EXE_SIZE)}. Обновление отменено.")
                        fh.write(chunk)
            if total >= MIN_EXE_SIZE:
                with dest.open("rb") as fh:
                    if fh.read(2) != b"MZ":
                        raise UpdaterError("Скачанный файл не похож на exe (нет подписи MZ).")
                return dest
            raise UpdaterError(f"Скачан слишком маленький файл ({_size_text(total)}).")
        except UpdaterError:
            last_error = UpdaterError(f"Не подходит {url}")
            continue
        except Exception as exc:
            last_error = _friendly_http(exc, url)
            continue
    raise last_error or UpdaterError("Не удалось скачать exe.")


def update_exe(repo=None, app_dir=None) -> tuple[bool, str]:
    """Обновление замороженного exe: резервная копия старого, замена, перезапуск."""
    try:
        if not getattr(sys, "frozen", False):
            return (False, "Это не exe-сборка: обновляем только .py-код (обычное обновление).")
        app = Path(app_dir) if app_dir else app_root()
        old_exe = Path(sys.executable)
        if not old_exe.is_file():
            return (False, "Не нашли текущий exe — обновление отменено.")

        repo_text = str(repo or repo_from_config() or GITHUB_REPO).strip()
        parsed = parse_repo(repo_text)
        if not parsed:
            return (False, f"Неправильно указан репозиторий: «{repo_text}». Нужен вид «владелец/имя».")
        info = find_exe_release(parsed)
        if _version_tuple(info["version"]) <= _version_tuple(APP_VERSION):
            return (False, f"Версия актуальная: у вас {APP_VERSION}, на GitHub {info['version'] or '—'}.")

        tmp = DATA_DIR / "_update"
        tmp.mkdir(parents=True, exist_ok=True)
        new_exe = tmp / f"Видеоскачиватель-{info['version']}.exe"
        append_log(f"Обновление exe: проверяю {parsed[0]}/{parsed[1]}, версия {info['version']}")
        new_exe = download_exe(info["urls"], new_exe)

        backup_dir = DATA_DIR / "Архив" / f"{APP_VERSION}-backup-{_now_date()}" / "exe"
        try:
            backup_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(old_exe, backup_dir / "Видеоскачиватель.exe")
        except Exception as exc:
            return (False, f"Не удалось сохранить резервную копию старого exe: {exc}")

        from core.installer import schedule_restart
        ok, msg = schedule_restart(new_exe, old_exe)
        if ok:
            msg = (
                f"Обновление {APP_VERSION} -> {info['version']} готово: exe скачан и проверен, "
                f"старая версия в {backup_dir}. Приложение закроется и запустится новая версия."
            )
        append_log(f"Обновление exe: {msg}")
        return (ok, msg)
    except UpdaterError as exc:
        return (False, str(exc))
    except Exception as exc:
        return (False, f"Обновление exe не удалось: {exc}")


# ---------------------------------------------------------------- CLI
def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="core.updater",
        description="Обновление Видеоскачивателя с GitHub (zip, без запуска).",
    )
    parser.add_argument("--check", action="store_true", help="Проверить, есть ли новая версия")
    parser.add_argument("--repo", help="Репозиторий вида владелец/имя (по умолчанию — вшитый GITHUB_REPO)")
    parser.add_argument("--install", action="store_true", help="Установить обновление")
    parser.add_argument("--app-dir", help="Папка приложения (по умолчанию — папка проекта)")
    args = parser.parse_args(argv)

    repo = args.repo or repo_from_config()
    if args.install:
        ok, msg = run_update(repo, args.app_dir)
        print(("ОК: " if ok else "ОШИБКА: ") + msg)
        return 0 if ok else 1

    is_new, remote, msg = check_update(repo)
    print(f"Текущая версия: {APP_VERSION}")
    print(f"Версия на GitHub: {remote or '—'}")
    print(msg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
