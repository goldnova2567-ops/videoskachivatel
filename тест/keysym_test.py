"""Проверяет, какие формы событий Tk реально вызывают связку Ctrl+В на русской раскладке."""
import tkinter as tk

root = tk.Tk()
root.title("keysym test")
entry = tk.Entry(root)
entry.pack()
got = []


def cb(event):
    got.append((event.keysym, event.char, event.state))


for form in ("<Control-v>", "<Control-V>", "<Control-Cyrillic_ve>", "<Control-Cyrillic_VE>"):
    try:
        entry.bind(form, cb)
        print("bind ok:", form)
    except Exception as exc:
        print("bind fail:", form, exc)

root.update()

variants = [
    ("<Control-Cyrillic_ve>", {}),
    ("<Control-Cyrillic_VE>", {}),
    ("<KeyPress>", {"keysym": "Cyrillic_ve", "state": "0x04"}),
    ("<KeyPress>", {"keysym": "Cyrillic_ve"}),
    ("<KeyPress>", {"char": "в", "state": "0x04"}),
]
for name, kwargs in variants:
    try:
        entry.event_generate(name, **kwargs)
    except Exception as exc:
        print("generate fail:", name, kwargs, exc)
root.update()
print("срабатываний:", got)
root.destroy()
