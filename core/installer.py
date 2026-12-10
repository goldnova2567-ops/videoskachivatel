"""core/installer.py — установка и удаление Видеоскачивателя.

Как это устроено (без прав администратора и без подозрений Defender):
- приложение копирует САМО СЕБЯ (тот же exe) в выбранную папку;
- создаёт там data/, Скачанное/, Архив/, файл Uninstall.bat и ярлык;
- ничего не скачивает из интернета, не пишет в реестр, не запускает чужой код.

Пути с кириллицей передаются аргументами (cmd/PowerShell получают их в Unicode),
поэтому сами .bat-файлы остаются ASCII — их читают в кодовой странице OEM.

CLI:
    python -m core.installer --install "D:\\Видеоскачиватель"
    python -m core.installer --uninstall
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from core.config import (APP_NAME, APP_VERSION, app_root, DATA_DIR, append_log, ffmpeg_dirs,
                        FFMPEG_EXE, load_config, save_config)

EXE_NAME = "Видеоскачиватель.exe"
APP_DIR_NAME = "Видеоскачиватель"
# пути, в которые нельзя ставить «в корень» — туда добавляется папка приложения
NEVER_ROOTS = ("USERPROFILE", "HOME")


def default_install_dir() -> Path:
    """Стандартная папка установки.

    Если в компьютере есть диск, кроме C:, предлагаем ставить на него, чтобы
    приложение не мешало системному разделу. Иначе — папка пользователя.
    """
    for letter in "DEFGH":
        drive = Path(letter + ":\\")
        if drive.exists():
            return drive / APP_DIR_NAME
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / APP_DIR_NAME
    return Path.home() / APP_DIR_NAME


def normalize_install_path(text: str | Path | None) -> Path:
    """Пользователь мог ввести корень диска — тогда сами создаём папку приложения."""
    if isinstance(text, Path):
        text = str(text)
    text = (text or "").strip().strip('"').rstrip("\\/")
    if not text:
        return default_install_dir()
    if re.fullmatch(r"[A-Za-z]:", text):
        text = text + "\\"

    path = Path(text)
    # «D:», «D:\», «C:\Users» — это корень, в него класть нельзя
    is_root = str(path) == "" or path.parent == path or len(path.parts) == 1 and str(path).endswith(":")
    if is_root:
        return (path / APP_DIR_NAME).resolve()

    for env_name in NEVER_ROOTS:
        home = os.environ.get(env_name)
        if home and Path(home).resolve() == path.resolve():
            return (path / APP_DIR_NAME).resolve()

    # корень любого диска («C:\», «D:\») — приложение кладём в подпапку
    if re.fullmatch(r"[A-Za-z]:\\", str(path)):
        return (path / APP_DIR_NAME).resolve()
    return path.resolve()


def display_install_path(text: str | None) -> str:
    """Как путь будет показан в окне (чтобы было видно, что папка добавлена)."""
    if isinstance(text, Path):
        return str(text)
    return str(normalize_install_path(text))


# ---------------------------------------------------------------- ярлык

def create_shortcut(target_exe: Path, shortcut_path: Path, working_dir: Path) -> bool:
    """Создаёт .lnk через PowerShell + COM (WScript.Shell). Права не нужны."""
    script = (
        "$sh = New-Object -ComObject WScript.Shell; "
        f"$s = $sh.CreateShortcut('{shortcut_path}'); "
        f"$s.TargetPath = '{target_exe}'; "
        f"$s.WorkingDirectory = '{working_dir}'; "
        f"$s.Description = 'Видеоскачиватель {APP_VERSION}'; "
        "$s.Save(); Write-Output 'ok'"
    )
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-EncodedCommand", encoded],
            capture_output=True, text=True, timeout=30,
        )
        return result.returncode == 0 and shortcut_path.is_file()
    except Exception:
        return False


def desktop_dir() -> Path | None:
    profile = os.environ.get("USERPROFILE")
    if not profile:
        return None
    candidates = [Path(profile) / "Desktop", Path(profile) / "Рабочий стол"]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


# ---------------------------------------------------------------- файлы установки

UNINSTALL_BAT = """@echo off
rem Vidioskachivatel uninstaller: removes ONLY this application folder and its shortcuts.
set TARGET=%~1
if "%TARGET%"=="" set TARGET=%~dp0
for %%f in ("%~dp0*.exe") do (
  start "" "%%f" --uninstall "%TARGET%"
)
exit /b 0
"""

UNINSTALL_RUN_BAT = UNINSTALL_BAT

UPDATE_BAT = """@echo off
rem Vidioskachivatel updater: waits for the app to exit, replaces exe, starts the new one
set SRC=%~1
set DST=%~2
set PID=%~3
if "%PID%"=="" exit /b 1
taskkill /F /PID %PID% >nul 2>&1
powershell -NoProfile -Command "Start-Sleep -Seconds 6" >nul 2>&1
copy /y "%SRC%" "%DST%" >nul
del "%SRC%" >nul 2>&1
start "" "%DST%"
"""


def write_uninstaller(install_dir: Path) -> Path:
    """Файл Uninstall.bat в папке установки (как у обычных программ)."""
    path = install_dir / "Uninstall.bat"
    path.write_text(UNINSTALL_BAT, encoding="ascii")
    return path


def copy_ffmpeg_into(install_dir: Path) -> str:
    """Кладёт ffmpeg.exe в `data\\ffmpeg` папки установки — откуда бы он ни взялся.

    Почему это важно: у установщика (`setup_app.py`) ffmpeg внутрь НЕ вшит — в его
    spec стоит `excludes`, а `datas` пустая. Если копировать только из `DATA_DIR`,
    после установки папка `data\\ffmpeg` у пользователя остаётся пустой, и качества
    из YouTube (видео и звук отдельными потоками) склеить нечем.

    Порядок источников: уже распакованный файл приложения → файл внутри exe
    (для старых сборок — временная папка `_MEIPASS`) → imageio-ffmpeg.
    Возвращает короткую строку для сообщения, что именно скопировано.
    """
    dst_dir = install_dir / "data" / "ffmpeg"
    dst = dst_dir / FFMPEG_EXE
    if dst.is_file() and dst.stat().st_size > 0:
        return ""  # уже есть — не перезаписываем каждый раз

    sources: list[Path] = []

    # 1) файл, который приложение уже использует (data\ffmpeg, ffmpeg\ …)
    for folder in ffmpeg_dirs():
        candidate = folder / FFMPEG_EXE
        if candidate.is_file() and candidate.stat().st_size > 0:
            sources.append(candidate)

    # 2) файл, вшитый в exe — для установщика это единственный надёжный источник
    meipass = Path(getattr(sys, "_MEIPASS", "") or "")
    if str(meipass) and meipass.is_dir():
        bundled = meipass / "ffmpeg"
        if bundled.is_dir():
            sources.extend(sorted(p for p in bundled.glob("*.exe") if p.stat().st_size > 0))

    # 3) вместе с этим exe во временной папке (однофайловые сборки)
    exe_dir = Path(sys.executable).parent if getattr(sys, "frozen", False) else None
    if exe_dir is not None:
        for folder in (exe_dir / "ffmpeg", exe_dir / "_internal" / "ffmpeg", exe_dir / "data" / "ffmpeg"):
            if folder.is_dir():
                exe_file = folder / FFMPEG_EXE
                if exe_file.is_file():
                    sources.append(exe_file)
                sources.extend(sorted(p for p in folder.glob("*.exe") if p.stat().st_size > 0))

    # 4) imageio-ffmpeg (он есть в исходниках, может быть и в сборке)
    try:
        import imageio_ffmpeg

        packaged = Path(imageio_ffmpeg.get_ffmpeg_exe())
        if packaged.is_file():
            sources.append(packaged)
    except Exception:
        pass

    for source in sources:
        try:
            dst_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dst)
            if dst.is_file() and dst.stat().st_size > 0:
                append_log(f"Установка: ffmpeg скопирован из {source}")
                return "data\\ffmpeg\\ffmpeg.exe"
        except Exception as exc:
            append_log(f"Установка: ffmpeg не скопировался из {source} ({exc})")
            continue
    append_log("Установка: ffmpeg не найден ни в одном источнике — «data\\ffmpeg» осталась пустой")
    return ""


def write_install_info(install_dir: Path, extra_paths: list[Path]) -> Path:
    """Список файлов вне папки установки (ярлыки), которые удаляются вместе с программой."""
    path = install_dir / "uninstall-info.txt"
    lines = [str(p) for p in extra_paths if p]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return path


def write_install_readme(install_dir: Path) -> Path:
    path = install_dir / "КАК-ЗАПУСТИТЬ.md"
    path.write_text(
        f"# {APP_NAME} {APP_VERSION}\n\n"
        f"- Запускать: `Ярлык {APP_NAME}.lnk` или `{EXE_NAME}`.\n"
        "- Видео сохраняются в папку `Скачанное` рядом с программой.\n"
        "- Настройки и журнал — в `data\\config.json` и `data\\history.json`.\n"
        "- Обновление: «Настройки → Обновление» (берётся с GitHub).\n"
        "- Удаление: двойной клик по `Uninstall.bat` или кнопка «Удалить» в настройках.\n"
        "- Правовая информация: «Правовая-информация.md» в папке установки и кнопка "
        "«⚖ Права» в окне программы. Качай только тот контент, на который у тебя есть права.\n",
        encoding="utf-8",
    )
    return path


# ---------------------------------------------------------------- установка

def is_installed() -> bool:
    cfg = load_config()
    if not cfg.get("installed"):
        return False
    install_dir = Path(cfg.get("install_dir", ""))
    return install_dir.is_dir() and (install_dir / EXE_NAME).is_file()


def same_exe(install_dir: Path) -> bool:
    """Мы уже находимся в той папке, куда ставим приложение."""
    if not getattr(sys, "frozen", False):
        return False
    try:
        return Path(sys.executable).resolve() == (install_dir / EXE_NAME).resolve()
    except Exception:
        return False


def install(target: str | None = None, exe_source: str | Path | None = None) -> tuple[bool, str, Path]:
    """Ставит приложение в выбранную папку. Возвращает (успех, сообщение, путь)."""
    install_dir = normalize_install_path(target)

    try:
        install_dir.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        return (False, f"Не удалось создать папку {install_dir}: {exc}", install_dir)

    if not install_dir.is_dir():
        return (False, f"Папка {install_dir} существует, но это не папка.", install_dir)

    copied = []

    # 1) сам исполняемый файл
    exe_dst = install_dir / EXE_NAME
    if exe_source and Path(exe_source).is_file():
        try:
            shutil.copy2(Path(exe_source), exe_dst)
            copied.append(EXE_NAME)
        except Exception as exc:
            return (False, f"Не удалось скопировать программу в {install_dir}: {exc}", install_dir)
    elif getattr(sys, "frozen", False):
        exe_src = Path(sys.executable)
        if exe_src.is_file() and exe_src.resolve() != exe_dst.resolve():
            try:
                shutil.copy2(exe_src, exe_dst)
                copied.append(EXE_NAME)
            except Exception as exc:
                return (False, f"Не удалось скопировать программу в {install_dir}: {exc}", install_dir)
    else:
        # запуск из исходников: сначала пробуем готовый exe из dist/, иначе — код + батник
        root = app_root()
        exe_src = None
        for candidate in (root / "dist" / EXE_NAME, root / EXE_NAME, root / "dist" / "Видеоскачиватель.exe"):
            if candidate.is_file():
                exe_src = candidate
                break
        if exe_src:
            try:
                shutil.copy2(exe_src, exe_dst)
                copied.append(EXE_NAME)
            except Exception as exc:
                return (False, f"Не удалось скопировать exe из {exe_src}: {exc}", install_dir)
        else:
            try:
                (install_dir / "Запуск.bat").write_text(
                    "@echo off\r\nrem Vidioskachivatel: run from sources (Python 3.10+ required)\r\n"
                    "cd /d \"%~dp0\"\r\npython app.py\r\n",
                    encoding="ascii",
                )
                copied.append("код приложения и Запуск.bat (exe в dist/ не найден)")
            except Exception as exc:
                return (False, f"Не удалось создать Запуск.bat: {exc}", install_dir)
        try:
            for name in ("app.py", "requirements.txt"):
                if (root / name).is_file():
                    shutil.copy2(root / name, install_dir / name)
            for pkg in ("core", "gui"):
                if (root / pkg).is_dir():
                    (install_dir / pkg).mkdir(exist_ok=True)
                    for file in (root / pkg).glob("*.py"):
                        shutil.copy2(file, install_dir / pkg / file.name)
            if "код приложения" not in " ".join(copied):
                copied.append("код приложения")
        except Exception as exc:
            return (False, f"Не удалось скопировать код: {exc}", install_dir)

    # 2) рабочие папки
    for name in ("data", "Скачанное", "Архив"):
        try:
            (install_dir / name).mkdir(exist_ok=True)
        except Exception:
            pass

    # 3) переносим настройки, журнал и ffmpeg в папку установки
    src_data = DATA_DIR
    for name in ("config.json", "history.json", "log.txt"):
        src = src_data / name
        dst = install_dir / "data" / name
        if src.is_file() and not dst.is_file():
            try:
                shutil.copy2(src, dst)
                copied.append(f"data\\{name}")
            except Exception:
                pass
    ffmpeg_note = copy_ffmpeg_into(install_dir)
    if ffmpeg_note:
        copied.append(ffmpeg_note)

    # 4) настройки: путь сохранения всегда внутри папки установки
    config = install_dir / "data" / "config.json"
    base = load_config()
    base["out_dir"] = str(install_dir / "Скачанное")
    base["installed"] = True
    base["install_dir"] = str(install_dir)
    try:
        config.write_text(json.dumps(base, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

    # 4) файлы сопровождения
    write_uninstaller(install_dir)
    write_install_readme(install_dir)

    # 5) ярлыки (инфо-файл пишем заранее, чтобы папка сразу считалась установленной)
    write_install_info(install_dir, [])
    shortcuts = []
    exe_path = install_dir / EXE_NAME
    launcher = exe_path if exe_path.is_file() else (install_dir / "Запуск.bat")
    if launcher.is_file():
        local_lnk = install_dir / f"Ярлык {APP_NAME}.lnk"
        if create_shortcut(launcher, local_lnk, install_dir):
            shortcuts.append(local_lnk)
        desk = desktop_dir()
        if desk:
            desk_lnk = desk / f"{APP_NAME}.lnk"
            if create_shortcut(launcher, desk_lnk, install_dir):
                shortcuts.append(desk_lnk)

    write_install_info(install_dir, shortcuts)

    cfg = load_config()
    cfg["installed"] = True
    cfg["install_dir"] = str(install_dir)
    cfg["install_asked"] = True
    save_config(cfg)

    where = ", ".join(copied) if copied else "программа уже здесь"
    return (True, f"Установлено в {install_dir} ({where}). Ярлыков создано: {len(shortcuts)}", install_dir)


def uninstall() -> tuple[bool, str]:
    """Готовит удаление папки установки: копирует себя в TEMP и запускает там --uninstall."""
    cfg = load_config()
    install_dir = Path(cfg.get("install_dir") or app_root())
    if not looks_like_install_dir(install_dir):
        return (False, f"{install_dir} — не папка установки (нет uninstall-info.txt). "
                       "Портабльную версию удалять не нужно: просто закройте программу.")

    if getattr(sys, "frozen", False):
        source_exe = Path(sys.executable)
        command = None
    else:
        source_exe = None
        command = [sys.executable, str(Path(__file__).resolve().parent.parent / "app.py"),
                   "--uninstall", str(install_dir)]

    if command is None:
        temp_exe = Path(tempfile.gettempdir()) / "vsk-uninstall.exe"
        try:
            shutil.copy2(source_exe, temp_exe)
        except Exception as exc:
            return (False, f"Не удалось подготовить удаление: {exc}")
        command = [str(temp_exe), "--uninstall", str(install_dir)]

    try:
        subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return (True, f"Удаление запущено: будет удалена только папка {install_dir} и ярлыки, "
                      "которые в неё ведут.")
    except Exception as exc:
        return (False, f"Не удалось запустить удаление: {exc}")


def schedule_restart(new_exe: Path, old_exe: Path) -> tuple[bool, str]:
    """Замена exe после закрытия текущего процесса и запуск новой версии."""
    temp_bat = Path(tempfile.gettempdir()) / "vsk-update-run.bat"
    temp_bat.write_text(UPDATE_BAT, encoding="ascii")
    try:
        env = dict(os.environ, VSK_TARGET=str(old_exe.parent), VSK_DST=str(old_exe))
        subprocess.Popen(
            ["cmd", "/c", str(temp_bat), str(new_exe), str(old_exe), str(os.getpid())],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
        )
        return (True, "Обновление скачано. Приложение закроется и запустится новая версия.")
    except Exception as exc:
        return (False, f"Не удалось подготовить перезапуск: {exc}")


def looks_like_install_dir(path: Path) -> bool:
    """Папка installation — только если там есть наши маркеры, а не корень диска."""
    if not path.is_dir():
        return False
    text = str(path).rstrip("\\")
    if re.fullmatch(r"[A-Za-z]:", text):
        return False
    if not path.exists():
        return False
    forbidden = {"Windows", "System32", "Program Files", "ProgramData", "Users"}
    if path.name in forbidden:
        return False
    return (path / "uninstall-info.txt").is_file()


def kill_app_processes(exe_path: str) -> int:
    """Закрывает ТОЛЬКО процессы, чей путь ровно равен exe_path (и не сам установщик)."""
    env = dict(os.environ, VSK_EXE=exe_path, VSK_SELF=str(os.getpid()))
    code = ("Get-Process | Where-Object { $_.Path -eq $env:VSK_EXE -and "
            "$_.Id -ne $env:VSK_SELF } | Stop-Process -Force")
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", code], timeout=25, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 0
    except Exception:
        return 1


def remove_our_shortcuts(exe_path: str, extra: list[str] | None = None) -> int:
    """Удаляет ярлыки, которые ведуть в наш exe: сначала записанные, потом поиск по содержимому."""
    removed = 0
    needles = []
    for encoding in ("utf-16-le", "cp1251", "utf-8"):
        try:
            needles.append(exe_path.encode(encoding))
        except Exception:
            pass

    candidates = list(extra or [])
    for folder in (desktop_dir(), Path(os.environ.get("USERPROFILE", ""))):
        if folder:
            candidates.extend(str(lnk) for lnk in folder.glob("*.lnk"))

    seen = set()
    for lnk_path in candidates:
        path = Path(lnk_path)
        if str(path) in seen or not path.is_file() or path.suffix.lower() != ".lnk":
            continue
        seen.add(str(path))
        try:
            if any(needle in path.read_bytes() for needle in needles):
                path.unlink()
                removed += 1
        except Exception:
            pass
    return removed


def schedule_delete(path: Path, delay: int = 10) -> bool:
    """Поздно удалить папку, если файл ещё занят: батник живёт в TEMP, а не в папке установки."""
    bat = Path(tempfile.gettempdir()) / "vsk-delete-dir.bat"
    bat.write_text(
        "@echo off\r\n"
        f'powershell -NoProfile -Command "Start-Sleep -Seconds {delay}" >nul 2>&1\r\n'
        'rd /s /q "%~1"\r\n',
        encoding="ascii",
    )
    try:
        subprocess.Popen(["cmd", "/c", str(bat), str(path)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def log_uninstall(message: str) -> None:
    """Пишет в TEMP — видно, что именно сделал установщик удаления."""
    try:
        Path(tempfile.gettempdir()).joinpath("vsk-uninstall-log.txt").write_text(
            f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {message}\n", encoding="utf-8")
    except Exception:
        pass


def run_uninstaller(target: str | Path) -> int:
    """Удаление папки установки. Трогает только её и ярлыки, ведущие в неё."""
    raw = str(target).strip().strip('"').rstrip("\\")
    path = Path(raw).resolve()
    if not looks_like_install_dir(path):
        log_uninstall(f"отказ: {path} не похожа на папку установки")
        print(f"Нечего удалять: {path} — это не папка установки "
              "(нет uninstall-info.txt). Портабльную версию просто закройте.")
        return 1

    exe_path = str(path / EXE_NAME)

    # Если удаление запустил сам exe из папки установки — он блокирует себя.
    # Копируем себя в TEMP и продолжаем уже оттуда.
    if getattr(sys, "frozen", False):
        try:
            if Path(sys.executable).resolve() == Path(exe_path).resolve():
                temp_exe = Path(tempfile.gettempdir()) / "vsk-uninstall.exe"
                shutil.copy2(sys.executable, temp_exe)
                subprocess.Popen([str(temp_exe), "--uninstall", str(path)],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                log_uninstall(f"перезапуск удаления из {temp_exe}")
                print(f"Удаление запущено: будет убрана только папка {path}.")
                return 0
        except Exception as exc:
            log_uninstall(f"не удалось перезапустить удаление: {exc}")

    for _ in range(2):
        kill_app_processes(exe_path)
        time.sleep(3)

    extra = []
    info = path / "uninstall-info.txt"
    if info.is_file():
        try:
            extra = [line.strip() for line in info.read_text(encoding="utf-8").splitlines() if line.strip()]
        except Exception:
            extra = []

    shortcuts = remove_our_shortcuts(exe_path, extra)

    error = None
    for _ in range(3):
        try:
            shutil.rmtree(path)
            error = None
            break
        except Exception as exc:
            error = exc
            time.sleep(2)

    if error is None:
        log_uninstall(f"удалено: {path}, ярлыков убрано: {shortcuts}")
        print(f"Удалено: {path}. Ярлыков убрано: {shortcuts}")
        return 0

    if schedule_delete(path):
        log_uninstall(f"отложено удаление {path}: {error}")
        print(f"Папка {path} будет удалена через 10 секунд "
              f"(файл ещё используется). Ярлыков убрано: {shortcuts}")
        return 0

    log_uninstall(f"ошибка удаления {path}: {error}")
    print(f"Не удалось удалить папку: {error}")
    return 1


def system_requirements() -> str:
    """Короткие требования — их показывают в окне установки и в «О программе»."""
    return (
        "Требования к системе\n"
        "- Windows 10 или 11, 64-бит.\n"
        "- Свободное место: около 200 МБ для программы (видео — отдельно).\n"
        "- Оперативной памяти: 2 ГБ и больше.\n"
        "- Интернет для проверки ссылки и скачивания.\n"
        "- Ничего дополнительно устанавливать не нужно: всё уже внутри exe."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="core.installer", description="Установка и удаление Видеоскачивателя")
    parser.add_argument("--install", help="папка установки (корень диска — сами добавим папку)")
    parser.add_argument("--uninstall", action="store_true", help="запустить удаление")
    parser.add_argument("--check", action="store_true", help="показать, установлен ли")
    args = parser.parse_args()

    if args.install:
        ok, message, path = install(args.install)
        print(("ОК: " if ok else "ОШИБКА: ") + message)
        raise SystemExit(0 if ok else 1)
    if args.uninstall:
        ok, message = uninstall()
        print(("ОК: " if ok else "ОШИБКА: ") + message)
        raise SystemExit(0 if ok else 1)
    cfg = load_config()
    print("установлен:", is_installed(), "| папка:", cfg.get("install_dir") or str(app_root()))
