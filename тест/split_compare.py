"""Сравнение: все функции/методы/константы из прежнего app.py должны присутствовать в модулях.

Сравнение по AST: имя + исходный текст узла (ast.unparse), чтобы видеть, что код перенесён
буквально, а не переписан. Классы разбираются на методы.
"""
import ast
import pathlib

root = pathlib.Path(__file__).resolve().parent.parent
original = root / "Архив" / "1.1-2026-12-04" / "код" / "app.py"


def units_of(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out[node.name] = ast.unparse(node)
            if isinstance(node, ast.ClassDef):
                for member in node.body:
                    if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        out[f"{node.name}.{member.name}"] = ast.unparse(member)
                    elif isinstance(member, ast.Assign):
                        for target in member.targets:
                            if isinstance(target, ast.Name):
                                out[f"{node.name}.{target.id}"] = ast.unparse(member.value)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    out[target.id] = ast.unparse(node.value)
    return out


old = units_of(original)

new = {}
for name in ["app.py", "core/config.py", "core/palette.py", "core/utils.py", "core/probe.py",
             "core/downloader.py", "core/cli.py", "gui/widgets.py", "gui/settings_window.py", "gui/app.py"]:
    for key, text in units_of(root / name).items():
        if key in new:
            print(f"Дубль: {key} встречается в двух модулях")
        new[key] = text

missing, changed = [], []
for key, text in old.items():
    if key not in new:
        missing.append(key)
    elif new[key] != text:
        changed.append(key)

print(f"единиц в прежнем app.py: {len(old)}")
print(f"перенесено без изменений: {len(old) - len(missing) - len(changed)}")
print(f"не найдено в модулях: {missing or 'нет'}")
print(f"текст отличается: {changed or 'нет'}")

for key in changed:
    print("\n----", key)
    print("старый:", old[key][:300])
    print("новый :", new[key][:300])
