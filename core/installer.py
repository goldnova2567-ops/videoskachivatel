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

from core.config import (APP_NAME, APP_VERSION, app_root, DATA_DIR, load_config, save_config)

EXE_NAME = "Видеоскачиватель.exe"
APP_DIR_NAME = "Видеоскачиватель"
# пути, в которые нельзя ставить «в корень» — туда добавляется папка приложения
NEVER_ROOTS = ("USERPROFILE", "HOME")


def default_install_dir() -> Path:
    """Стандартный путь установки для всех.

    Правило владельца машины: всё приложение живёт на F:\\AI. Если такого диска нет,
    берём стандартную папку пользователя (%LOCALAPPDATA%).
    """
    if Path("F:\\AI").exists():
        return Path("F:\\AI\\12-Приложения") / APP_DIR_NAME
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
        return path / APP_DIR_NAME

    for env_name in NEVER_ROOTS:
        home = os.environ.get(env_name)
        if home and Path(home).resolve() == path.resolve():
            return path / APP_DIR_NAME

    # «F:\AI» — тоже корень рабочей папки, приложение кладём в подпапку
    if str(path).upper() in ("F:\\AI", "C:\\"):
        return path / APP_DIR_NAME
    return path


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
rem Vidioskachivatel uninstaller. Copies itself to TEMP so the app folder can be deleted.
set TARGET=%~1
if "%TARGET%"=="" set TARGET=%~dp0
if "%~2"=="run" goto real
copy /y "%~f0" "%TEMP%\\vsk-uninstall.bat" >nul
start "" "%TEMP%\\vsk-uninstall.bat" "%TARGET%" run
exit /b 0
:real
set VSK_TARGET=%TARGET%
if "%TARGET:~-1%"=="\" exit /b 1
if not "%~3"=="" taskkill /F /PID %~3 >nul 2>&1
rd /s /q "%TARGET%"
del "%~f0" >nul 2>&1
powershell -NoProfile -Command "$f = $env:VSK_TARGET + 'uninstall-info.txt'; if (Test-Path $f) { Get-Content -Encoding UTF8 $f | ForEach-Object { if (Test-Path $_) { Remove-Item -Force -Recurse $_ } } }" >nul 2>&1
"""

UNINSTALL_RUN_BAT = """@echo off
rem real removal: waits for the app to close, then deletes the folder
set TARGET=%~1
set PID=%~2
if "%TARGET:~-1%"=="\" exit /b 1
ping -n 8 -w 1000 127.0.0.1 >nul
if not "%PID%"=="" taskkill /F /PID %PID% >nul 2>&1
powershell -NoProfile -Command "Get-Process | Where-Object { $_.Path -like ($env:VSK_TARGET + '*') } | Stop-Process -Force" >nul 2>&1
powershell -NoProfile -Command "$f = $env:VSK_TARGET + 'uninstall-info.txt'; if (Test-Path $f) { Get-Content -Encoding UTF8 $f | ForEach-Object { if (Test-Path $_) { Remove-Item -Force -Recurse $_ } } }" >nul 2>&1
rd /s /q "%TARGET%"
del "%~f0" >nul 2>&1
"""

UPDATE_BAT = """@echo off
rem Vidioskachivatel updater: waits for the app to exit, replaces exe, starts the new one
set SRC=%~1
set DST=%~2
set PID=%~3
powershell -NoProfile -Command "Start-Sleep -Seconds 6" >nul 2>&1
if not "%PID%"=="" taskkill /F /PID %PID% >nul 2>&1
powershell -NoProfile -Command "Get-Process | Where-Object { $_.Path -like ($env:VSK_DST + '*') } | Stop-Process -Force" >nul 2>&1
copy /y "%SRC%" "%DST%" >nul
del "%SRC%" >nul 2>&1
start "" "%DST%"
del "%~f0" >nul 2>&1
"""


def write_uninstaller(install_dir: Path) -> Path:
    """Файл Uninstall.bat в папке установки (как у обычных программ)."""
    path = install_dir / "Uninstall.bat"
    path.write_text(UNINSTALL_BAT, encoding="ascii")
    return path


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
        "- Удаление: двойной клик по `Uninstall.bat` или кнопка «Удалить» в настройках.\n",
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


def install(target: str | None = None) -> tuple[bool, str, Path]:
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
    if getattr(sys, "frozen", False):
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
    ffmpeg_src = src_data / "ffmpeg"
    if ffmpeg_src.is_dir():
        try:
            dst_ff = install_dir / "data" / "ffmpeg"
            dst_ff.mkdir(exist_ok=True)
            for f in ffmpeg_src.glob("*"):
                if f.is_file():
                    shutil.copy2(f, dst_ff / f.name)
            copied.append("data\\ffmpeg")
        except Exception:
            pass
    else:
        single_ff = src_data / "ffmpeg.exe"
        if single_ff.is_file():
            try:
                dst_ff = install_dir / "data" / "ffmpeg"
                dst_ff.mkdir(parents=True, exist_ok=True)
                shutil.copy2(single_ff, dst_ff / "ffmpeg.exe")
                copied.append("data\\ffmpeg\\ffmpeg.exe")
            except Exception:
                pass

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

    # 5) ярлыки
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
    """Готовит удаление папки установки и закрывает приложение."""
    cfg = load_config()
    install_dir = Path(cfg.get("install_dir") or app_root())
    if not install_dir.is_dir():
        return (False, f"Папка установки не найдена: {install_dir}")

    bat = install_dir / "Uninstall.bat"
    if not bat.is_file():
        write_uninstaller(install_dir)

    # запускаем копию из TEMP, чтобы папку можно было удалить
    temp_bat = Path(tempfile.gettempdir()) / "vsk-uninstall-run.bat"
    temp_bat.write_text(UNINSTALL_RUN_BAT, encoding="ascii")
    try:
        subprocess.Popen(
            ["cmd", "/c", str(temp_bat), str(install_dir), str(os.getpid())],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return (True, f"Удаление запущено: папка {install_dir} будет удалена через несколько секунд.")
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


def system_requirements() -> str:
    """Короткий текст требований — его показывают в «О программе» и в README."""
    return (
        "Требования к системе\n"
        "- Windows 10 или 11 (64-bit). На Windows 7/8 не проверялось.\n"
        "- Свободно около 200 МБ на диске (сам файл ~75 МБ + ffmpeg внутри него).\n"
        "- Оперативной памяти: 2 ГБ и больше.\n"
        "- Интернет для проверки ссылки и скачивания.\n"
        "- Антивирус: Defender обычно не мешает; если блокирует — добавьте папку "
        "программы в исключения.\n"
        "- Python не нужен: готовый exe работает сам. Для сборки из кода нужен Python 3.10+."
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
