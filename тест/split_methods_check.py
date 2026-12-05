"""Проверка: методы, перенесённые в mixin, совпадают по тексту (сравнение по имени метода)."""
import ast
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

root = pathlib.Path(__file__).resolve().parent.parent
original = root / "Архив" / "1.1-2026-12-04" / "код" / "app.py"


def methods_of(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for member in node.body:
                if isinstance(member, ast.FunctionDef):
                    out[member.name] = (node.name, ast.unparse(member))
                elif isinstance(member, ast.Assign):
                    for target in member.targets:
                        if isinstance(target, ast.Name):
                            out[target.id] = (node.name, ast.unparse(member.value))
    return out


old = methods_of(original)
new = {}
for name in ["core/downloader.py", "core/probe.py", "core/cli.py", "core/config.py", "core/utils.py",
             "core/palette.py", "gui/widgets.py", "gui/settings_window.py", "gui/app.py"]:
    for key, value in methods_of(root / name).items():
        new[key] = (name, value[1])

ok, bad = [], []
for key, (cls, text) in old.items():
    if key in ("App",):
        continue
    if key not in new:
        bad.append(f"{cls}.{key} — не найден ни в одном модуле")
    elif new[key][1] != text:
        bad.append(f"{cls}.{key} — текст отличается (новый в {new[key][0]})")
    else:
        ok.append(f"{cls}.{key} -> {new[key][0]}")

print("methods checked:", len(old) - 1)
print("identical:", len(ok))
for line in ok:
    print("  OK", line)
if bad:
    print("ПРОБЛЕМЫ:")
    for line in bad:
        print("  ", line)
else:
    print("проблем нет")
