import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

TODAY = "2026-12-05"
root = Path(r"F:\AI")

journal = root / "04-Рабочая-память" / "Разработчик" / "Журнал.md"
text = journal.read_text(encoding="utf-8")

rows = [
    "| 2026-12-05 | Апдейтер писал «не удалось определить версию» | искал `APP_VERSION` только в `app.py` | после модульной разбивки версия живёт в `core\\config.py` | `_remote_version()` проверяет `app.py`, затем `core/config.py` |",
    "| 2026-12-05 | Публикация файлов с русскими именами на GitHub падала | `UnicodeEncodeError: 'ascii' codec` в URL | путь в URL не экранирован | `urllib.parse.quote(path, safe=\"/\")` перед запросом |",
    "| 2026-12-05 | Проверка существования репозитория завершала скрипт | `SystemExit` при 404 | GitHub API возвращает 404 как ошибку | `api()` возвращает `{}` для 404, а не выбрасывает |",
    "| 2026-12-05 | Ярлык не создавался через VBS/`New-Item` | `cscript` не читает UTF-8, у `New-Item` нет `-WorkingDirectory` | кириллица в путях + ограничения PowerShell | PowerShell `-EncodedCommand` (UTF-16LE) + COM `WScript.Shell.CreateShortcut`, без `Icon` |",
    "| 2026-12-05 | **Катастрофа: `rd /s /q` удалил содержимое `F:\\AI`** | `cmd /c \"rd /s /q \\\"путь\\\"\"` из PowerShell: `\\\"` интерпретировался cmd как отдельный аргумент `\\` (корень диска) | cmd не понимает PowerShell-экранирование кавычек; кириллица в OEM-кодовой странице | разрушительные операции только через Python с абсолютным путём, проверенным перед удалением; никогда не давать cmd корень диска; перед удалением — `print(repr(target))` |",
    "| 2026-12-05 | После удаления нельзя было восстановить работу | файловая система не знает о намерениях | `rd /s /q` идёт мимо корзины | транскрипты сессий DSH (`%USERPROFILE%\\.dsh\\sessions\\…\\session.v4.jsonl.zstd`) содержат все `write`/`edit` вызовы — из них восстанавливается текст файлов |",
]

add = "\n".join(rows) + "\n"
if rows[0] not in text:
    journal.write_text(text.rstrip() + "\n" + add, encoding="utf-8")
print("журнал ошибок дополнен")

rule = root / "01-Инструкции" / "Разбор-ошибок.md"
rtext = rule.read_text(encoding="utf-8")
block = f"""
## Правила опасных операций (добавлено {TODAY})

1. **Никогда** не выполнять удаление через `cmd /c "rd /s /q …"` из PowerShell: кавычки
   ломаются, и аргумент превращается в корень диска.
2. Удалять файлы/папки только через Python (`shutil.rmtree`) или PowerShell `Remove-Item`,
   причём путь задавать отдельной переменной и **печатать его перед удалением**.
3. Перед любой операции удаления — проверка, что путь не является корнём диска
   (`Path(target).drive` и `len(Path(target).parts) > 1`).
4. Крупные изменения в `F:\\AI` предварительно копировать в `11-Бэкапы\` или `Архив\`.
"""
if "Правила опасных операций" not in rtext:
    rule.write_text(rtext.rstrip() + "\n" + block, encoding="utf-8")
print("инструкция дополнена")

task = root / "07-Журналы-задач" / "Активные" / "видеоскачиватель.md"
ttext = task.read_text(encoding="utf-8")
section = f"""
## Публикация на GitHub и донат (2026-12-05)

- Репозиторий: `https://github.com/goldnova2567-ops/videoskachivatel` (65 файлов, публичный).
- Публикация без git: скрипт `тест\\github_publish.py` через GitHub API (нужен токен в `data\\github_token.txt`).
- В `data\\config.json` записаны `github_repo` и `donate_url` (`https://www.donationalerts.com/r/mylordnewbie`).
- Апдейтер определяет версию из `app.py` **или** `core\\config.py`.
- Пересобран exe 2.1 (75 051 462 Б) — бинарник утрачен при инциденте 2026-12-05, код в `Архив\2.1-2026-12-05\код\`.

## Инцидент 2026-12-05: удаление содержимого `F:\AI`

- Причина: `cmd /c "rd /s /q \"…\""` из PowerShell получил аргумент `\` (корень `F:\`) и
  удалил всё содержимое `F:\AI` (корзины нет).
- Восстановлено из транскриптов сессий DSH: 139 текстовых файлов памяти и кода;
  код приложения сверен с репозиторием GitHub; `data\ffmpeg\ffmpeg.exe` восстановлен
  из `imageio_ffmpeg` (105 423 872 Б — совпадает); `data\config.json` и `data\history.json` пересозданы.
- Не восстановимо: скриншоты `тест\shots\*.png`, собранный exe 2.1, папка `Скачанное` (пустая).
- Вывод: разрушительные команды — только через Python с явным абсолютным путём.
"""
if "Инцидент 2026-12-05" not in ttext:
    task.write_text(ttext.rstrip() + "\n" + section, encoding="utf-8")
print("журнал задачи дополнен")

registry = root / "12-Приложения" / "Видеоскачиватель" / "Архив" / "Реестр-версий.md"
reg = registry.read_text(encoding="utf-8")
note = f"""
> **Важно (2026-12-05):** собранный exe 2.1 был утрачен вместе с папкой `Архив` при
> случайном удалении `F:\\AI`. Код 2.1 восстановлен из GitHub-репозитория в
> `Архив\\2.1-2026-12-05\\код\\`; exe нужно пересобрать.
"""
if "был утрачен" not in reg:
    registry.write_text(reg.replace("## Как пользоваться архивом", note + "\n## Как пользоваться архивом", 1), encoding="utf-8")
print("реестр версий дополнен")
