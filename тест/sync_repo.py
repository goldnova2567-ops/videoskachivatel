"""Синхронизировать код приложения в Архив\\github-репозиторий для публикации."""
import pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = ROOT / "Архив" / "github-репозиторий"
SKIP_DIRS = {"dist", "build", "Песочка-Установка", "__pycache__", "data", "Скачанное", "Архив", "shots"}
SKIP_NAMES = {"github_token.txt"}

count = 0
for path in ROOT.rglob("*"):
    if not path.is_file():
        continue
    rel = path.relative_to(ROOT)
    parts = rel.parts
    if parts[0] in SKIP_DIRS:
        continue
    if any(p in SKIP_DIRS for p in parts[:-1]):
        continue
    if path.name in SKIP_NAMES or path.suffix.lower() not in {".py", ".md", ".txt", ".png"}:
        continue
    dest = REPO / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dest)
    count += 1
print("copied", count, "files to", REPO)
