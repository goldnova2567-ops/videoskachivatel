"""Палитра: темы интерфейса и базные цвета. Цвета править только здесь."""

from __future__ import annotations

ACCENT = "#2f6fed"
ACCENT_SOFT = "#1b3a6b"
BG = "#0f1420"
CARD = "#161d2c"
TEXT = "#e8edf5"
MUTED = "#8b96a8"

# Темы: палитра всей оболочки.
#   "stars"  — звёздное небо на фоне окна
#   "green"  — цвет трекера готовности
#   "mode"   — appearance_mode customtkinter ("light" / "dark")
THEMES = {
    "Светлая": {
        "bg": "#eef2f7", "card": "#ffffff", "inner": "#f3f6fb", "deep": "#e7ecf3",
        "accent": "#2f6fed", "accent_soft": "#1b3a6b", "accent_light": "#bcd4ff", "text": "#16202f", "muted": "#5a6779",
        "idle": "#e6ecf4", "border": "#c8d3e0", "neutral": "#d7e0ea", "neutral_soft": "#c3cfdb",
        "log": "#f2f6fb", "green": "#1f9d55", "stars": False, "margin": 16, "gap": 10,
        "button_text": "#16202f", "mode": "light",
    },
    "Тёмная": {
        "bg": "#0f1420", "card": "#161d2c", "inner": "#121826", "deep": "#0d1320",
        "accent": "#2f6fed", "accent_soft": "#1b3a6b", "accent_light": "#4b8cff", "text": "#e8edf5", "muted": "#8b96a8",
        "idle": "#1c2534", "border": "#2b3749", "neutral": "#3a4353", "neutral_soft": "#2b3341",
        "log": "#0b1017", "green": "#22c55e", "stars": False, "margin": 16, "gap": 10,
        "button_text": "#ffffff", "mode": "dark",
    },
    "Космос": {
        "bg": "#04060d", "card": "#0e1527", "inner": "#0a1220", "deep": "#060d18",
        "accent": "#7a5cff", "accent_soft": "#3a2a78", "accent_light": "#9b7dff", "text": "#f4f8ff", "muted": "#a3b2cf",
        "idle": "#141e30", "border": "#31405f", "neutral": "#26314a", "neutral_soft": "#1a2337",
        "log": "#03060c", "green": "#3dd68c", "stars": True, "margin": 24, "gap": 20,
        "button_text": "#ffffff", "mode": "dark",
    },
    # «Барби» — пудрово-розовая, в духе фильма «Барби»: много белого, алый акцент, мягкий розовый фон
    "Барби": {
        "bg": "#f3d9e3", "card": "#ffffff", "inner": "#fdeaf1", "deep": "#f2c6d4",
        "accent": "#e91e63", "accent_soft": "#b0204f", "accent_light": "#f6a5c4", "text": "#3b2430", "muted": "#7a5c68",
        "idle": "#f6d3e0", "border": "#e3b6c6", "neutral": "#efc2d1", "neutral_soft": "#d9a6b8",
        "log": "#f7e3ec", "green": "#2fa36b", "stars": False, "margin": 16, "gap": 10,
        "button_text": "#ffffff", "mode": "light",
    },
}

DEFAULT_THEME = "Светлая"

# Старые названия тем, чтобы конфиг старых версий не ломался
ALIASES = {"Хайп": "Тёмная", "dark": "Тёмная", "light": "Светлая"}


def normalize_theme(name: str) -> str:
    name = (name or "").strip()
    name = ALIASES.get(name, name)
    return name if name in THEMES else DEFAULT_THEME


def theme_palette(name: str) -> dict:
    return THEMES[normalize_theme(name)]
