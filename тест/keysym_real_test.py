"""Реальный тест: активируем окно Tk и отправляем Ctrl+V через SendInput.

Показывает, обрабатывает ли Tk вставку сам и какой keysym приходит на русской раскладке.
"""
import ctypes
import time
import tkinter as tk

user32 = ctypes.windll.user32
events = []


def ctrl_key(vk):
    user32.keybd_event(0x11, 0, 0, 0)
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.06)
    user32.keybd_event(vk, 0, 2, 0)
    user32.keybd_event(0x11, 0, 2, 0)


root = tk.Tk()
root.title("paste test")
root.geometry("500x160")
entry = tk.Entry(root)
entry.pack()
entry.bind("<KeyPress>", lambda e: events.append((e.keysym, repr(e.char), e.state)))
entry.bind("<Control-Cyrillic_ve>", lambda e: events.append(("CYRILLIC_MATCH", repr(e.char), e.state)))
entry.bind("<Control-v>", lambda e: events.append(("CONTROL_V_MATCH", repr(e.char), e.state)))

hwnd = root.winfo_id()
root.update()
user32.ShowWindow(hwnd, 5)  # SW_SHOW
user32.SetForegroundWindow(hwnd)
time.sleep(0.4)
root.update()
entry.focus_set()
root.update()

root.clipboard_clear()
root.clipboard_append("ссылка-для-вставки")
root.update()

ctrl_key(0x56)  # Ctrl + физическая клавиша V
for _ in range(40):
    root.update()
    time.sleep(0.05)

print("события:", events)
print("в поле:", repr(entry.get()))
root.destroy()
