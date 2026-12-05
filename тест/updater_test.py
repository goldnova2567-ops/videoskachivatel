"""тест/updater_test.py — офлайн-проверка core/updater.py.

Ничего не устанавливается в реальную папку приложения: тест работает во временной папке.
Единственная сеть — проверка latest_version("yt-dlp/yt-dlp") (если сети нет, пункт пропускается).

Запуск:  python тест\\updater_test.py
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.updater import (  # noqa: E402
    GITHUB_REPO,
    UpdaterError,
    check_update,
    download_zip,
    github_url,
    install_from_stage,
    latest_version,
    parse_repo,
    repo_from_config,
    unpack_stage,
    _version_tuple,
)

FAILED = []


def check(name: str, condition: bool, detail: str = "") -> None:
    if condition:
        print(f"  OK   {name}{(' — ' + detail) if detail else ''}")
    else:
        FAILED.append(name)
        print(f"  FAIL {name}{(' — ' + detail) if detail else ''}")


# ---------------------------------------------------------------- 1. parse_repo
print("1) parse_repo")
check("владелец/имя", parse_repo("vlad/app") == ("vlad", "app"), str(parse_repo("vlad/app")))
check("пробелы", parse_repo("  Vlad  /  Videodownloader  ") == ("Vlad", "Videodownloader"))
check("полная ссылка", parse_repo("https://github.com/Vlad/Video/.git") == ("Vlad", "Video"))
check("пустая строка", parse_repo("") is None)
check("без слэша", parse_repo("Видеоскачиватель") is None)
check("три части", parse_repo("a/b/c") is None)

# ---------------------------------------------------------------- 2. сравнение версий
print("2) _version_tuple")
check("v2.1 vs 2.0", _version_tuple("v2.1") > _version_tuple("2.0"))
check("2.0 vs 2.0 равны", _version_tuple("2.0") == _version_tuple("2.0"))
check("2.0.1 > 2.0", _version_tuple("2.0.1") > _version_tuple("2.0"))
check("10.0 > 2.9", _version_tuple("10.0") > _version_tuple("2.9"))
check("пустое = (0,0,0)", _version_tuple("") == (0, 0, 0))

# ---------------------------------------------------------------- 3. latest_version (сеть)
print("3) latest_version (реальный запрос к yt-dlp/yt-dlp)")
try:
    info = latest_version("yt-dlp/yt-dlp")
    check("получена версия", bool(info.get("version")), f"version={info['version']} tag={info.get('tag')}")
    check("есть ссылка на zip", bool(info.get("url")), info.get("url", ""))
except UpdaterError as exc:
    print(f"  SKIP сеть недоступна: {exc}")

# ---------------------------------------------------------------- 4. репозиторий вшит в код
print("4) репозиторий обновлений (вшит, поля в настройках нет)")
check("вшитый репозиторий", GITHUB_REPO == "goldnova2567-ops/videoskachivatel", GITHUB_REPO)
check("взят из config.json, если там записан", bool(repo_from_config()), repo_from_config())
check("ссылка собрана", github_url() == "https://github.com/" + repo_from_config(), github_url())
_new, _remote, message = check_update("не-репозиторий")
check("неправильный репозиторий — понятный отказ", (not _new) and "владелец/имя" in message, message)
try:
    info = latest_version(GITHUB_REPO)
    check("своя версия найдена на GitHub", bool(info.get("version")),
          f"version={info['version']} tag={info.get('tag')}")
except UpdaterError as exc:
    print(f"  SKIP сеть недоступна: {exc}")

# ---------------------------------------------------------------- 5. распаковка и установка (временная папка)
print("5) unpack_stage + install_from_stage (временная папка)")
tmp = Path(tempfile.mkdtemp(prefix="updater_test_"))

# «новый код» в виде zip, как его отдаёт GitHub: папка repo-main/ внутри
fake_stage_root = tmp / "repo-main"
(fake_stage_root / "core").mkdir(parents=True)
(fake_stage_root / "gui").mkdir(parents=True)
(fake_stage_root / "app.py").write_text('"""новый вход"""\nAPP_VERSION = "2.1"\nprint("new")\n', encoding="utf-8")
(fake_stage_root / "core" / "config.py").write_text('APP_VERSION = "2.1"\n', encoding="utf-8")
(fake_stage_root / "gui" / "app.py").write_text('class App:\n    pass\n', encoding="utf-8")
(fake_stage_root / "core" / "not_python.exe").write_bytes(b"MM")        # ловушка: exe не трогаем
(fake_stage_root / "README.md").write_text("новый readme", encoding="utf-8")

zip_path = tmp / "fake.zip"
with zipfile.ZipFile(zip_path, "w") as zf:
    for f in fake_stage_root.rglob("*"):
        zf.write(f, f.relative_to(tmp))

app_dir = tmp / "приложение"
app_dir.mkdir()
(app_dir / "app.py").write_text('APP_VERSION = "2.0"\nprint("old")\n', encoding="utf-8")
(app_dir / "core").mkdir()
(app_dir / "core" / "config.py").write_text('APP_VERSION = "2.0"\n', encoding="utf-8")
(app_dir / "gui").mkdir()
(app_dir / "gui" / "app.py").write_text('class App:\n    pass  # old\n', encoding="utf-8")
(app_dir / "app.exe").write_bytes(b"MM")   # exe в приложении должен остаться нетронутым

try:
    stage = unpack_stage(zip_path, tmp / "stage")
    check("найдена папка с app.py", stage.name == "repo-main", str(stage))
    ok, msg = install_from_stage(stage, app_dir)
    check("установка ok", ok, msg)
    check("app.py обновлён", "2.1" in (app_dir / "app.py").read_text(encoding="utf-8"))
    check("core/config.py обновлён", "2.1" in (app_dir / "core" / "config.py").read_text(encoding="utf-8"))
    check("gui/app.py обновлён", "# old" not in (app_dir / "gui" / "app.py").read_text(encoding="utf-8"))
    check("exe не тронут", (app_dir / "app.exe").read_bytes() == b"MM")
    check("в приложение не попал .exe", not (app_dir / "core" / "not_python.exe").exists())
    check("в приложение не попал README", not (app_dir / "README.md").exists())
    backups = list((app_dir / "Архив").glob("*-backup-*"))
    check("создан Архив с резервной копией", bool(backups), str(backups[0] if backups else ""))
    old = backups[0] / "код" / "app.py" if backups else None
    check("старый app.py в backup", old and "2.0" in old.read_text(encoding="utf-8"), str(old))
except UpdaterError as exc:
    check("распаковка/установка без ошибок", False, str(exc))

# ---------------------------------------------------------------- 6. отказ на неподходящем архиве
print("6) архив без app.py — отказ")
bad_zip = tmp / "bad.zip"
with zipfile.ZipFile(bad_zip, "w") as zf:
    zf.writestr("whatever-main/notes.txt", "нет кода")
try:
    unpack_stage(bad_zip, tmp / "stage_bad")
    check("отказ при отсутствии app.py", False, "не отказал")
except UpdaterError as exc:
    check("отказ при отсутствии app.py", True, str(exc))

# ---------------------------------------------------------------- 7. download_zip: проверка размера
print("7) download_zip (локальный файл, проверка лимита размера)")
import core.updater as updater

saved = updater.MAX_ZIP_SIZE
try:
    updater.MAX_ZIP_SIZE = 10  # специально маленький лимит, чтобы проверить отказ
    try:
        download_zip(f"file:///{zip_path.as_posix()}", tmp / "downloaded.zip")
        check("отказ при превышении лимита", False, "лимит не сработал")
    except UpdaterError as exc:
        check("отказ при превышении лимита", True, str(exc))

    updater.MAX_ZIP_SIZE = 50 * 1024 * 1024
    got = download_zip(f"file:///{zip_path.as_posix()}", tmp / "downloaded_ok.zip")
    check("скачан и сохранён", got.is_file() and got.stat().st_size > 0, str(got))
finally:
    updater.MAX_ZIP_SIZE = saved

shutil.rmtree(tmp, ignore_errors=True)

print()
if FAILED:
    print("ПРОВАЛЕННЫЕ ПРОВЕРКИ: " + ", ".join(FAILED))
    raise SystemExit(1)
print("ТЕСТ ПРОЙДЕН")
