"""Оформление: масштаб, шрифты, размер окна и «космический» фон."""

from __future__ import annotations

from core.palette import theme_palette


class StyleMixin:
    """Мелочи оформления: размеры элементов, шрифты, размер окна."""

    BASE_WIDTH = 900
    BASE_HEIGHT = 960

    def s(self, value: int) -> int:
        """Размер элемента: растёт вместе с масштабом."""
        return max(1, int(value * self.scale))

    def font(self, size: int, bold: bool = False):
        weight = "bold" if bold else "normal"
        return ("Segoe UI", max(8, int(size * self.scale)), weight)

    def window_size(self) -> tuple[int, int]:
        """Окно растёт медленнее элементов: так масштаб видно, а не только «стало больше окно»."""
        grow = 1 + (self.scale - 1) * 0.35
        return int(self.BASE_WIDTH * grow), int(self.BASE_HEIGHT * grow)

    def apply_window_size(self) -> None:
        """Окно подстраивается под содержимое, чтобы ничего не обрезалось."""
        width, height = self.window_size()
        self.root.update_idletasks()
        needed_w = int(self.root.winfo_reqwidth())
        needed_h = int(self.root.winfo_reqheight())
        limit_h = max(400, int(self.root.winfo_screenheight()) - 60)
        self.root.geometry(f"{max(width, needed_w)}x{min(max(height, needed_h), limit_h)}")
        self.root.minsize(int(self.BASE_WIDTH * 0.75), int(self.BASE_HEIGHT * 0.55))


class CosmosMixin:
    """Фон темы «Космос»: туманности, звёзды, комета."""

    def draw_stars(self) -> None:
        """Фон «Космос»: туманность, Млечный Путь, планета и мерцающие звёзды."""
        import random

        canvas = self.bg_canvas
        width = max(self.s(self.BASE_WIDTH), int(canvas.winfo_width() or 1))
        height = max(self.s(self.BASE_HEIGHT), int(canvas.winfo_height() or 1))

        # туманности
        for _ in range(4):
            x = random.randint(0, width)
            y = random.randint(0, height)
            radius = random.randint(int(width * 0.12), int(width * 0.34))
            canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                               fill=random.choice(("#0b1430", "#101a3a", "#071026")), outline="")

        # Млечный Путь: диагональная полоса из мелких звёзд
        self.stars = []
        for i in range(140):
            t = i / 140
            x = int(width * (0.05 + 0.9 * t) + random.randint(-25, 25))
            y = int(height * (0.92 - 0.85 * t) + random.randint(-30, 30))
            r = random.choice((1, 1, 2))
            color = random.choice(("#dfe8f5", "#b9c7dc", "#8fb2ff", "#f4f8ff"))
            self.stars.append(canvas.create_oval(x - r, y - r, x + r, y + r, fill=color, outline=""))

        # обычные звёзды
        for _ in range(260):
            x = random.randint(0, width)
            y = random.randint(0, height)
            r = random.choice((1, 1, 2, 2, 3))
            color = random.choice(("#ffffff", "#e6f3ff", "#c9d6e8", "#8fb2ff", "#ffd9a0"))
            self.stars.append(canvas.create_oval(x - r, y - r, x + r, y + r, fill=color, outline=""))

        # планета в правом нижнем углу
        px, py = int(width * 0.88), int(height * 0.86)
        pr = max(26, int(width * 0.05))
        canvas.create_oval(px - pr, py - pr, px + pr, py + pr, fill="#14263f", outline="#2b4568")
        canvas.create_oval(px - pr // 2, py - pr // 2, px + pr // 2, py + pr // 2, fill="#1d3556", outline="")
        canvas.create_line(px - pr * 2, py, px + pr * 2, py, fill="#3a5c86", width=2)

    def twinkle(self) -> None:
        if theme_palette(self.theme)["stars"] and self.stars:
            import random

            colors = ("#ffffff", "#c9d6e8", "#8fb2ff", "#e6f3ff", "#41506b")
            for item in random.sample(self.stars, min(25, len(self.stars))):
                self.bg_canvas.itemconfig(item, fill=random.choice(colors))
            self.move_comet()
        self.root.after(900, self.twinkle)

    def move_comet(self) -> None:
        """Комета, которая раз в несколько кадров пересекает небо."""
        import random

        canvas = self.bg_canvas
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if width <= 1 or height <= 1:
            return

        if self.comet is None:
            self.comet = {"x": random.randint(0, width), "y": random.randint(0, height),
                         "vx": random.choice((-1, 1)), "vy": -1}

        comet = self.comet
        canvas.delete("comet")
        comet["x"] += comet["vx"] * 14
        comet["y"] += comet["vy"] * 14
        if comet["x"] < -60 or comet["x"] > width + 60 or comet["y"] < -60:
            comet["x"] = random.randint(0, width)
            comet["y"] = height + 30
            comet["vx"] = random.choice((-1, 1))
            comet["vy"] = -1
        canvas.create_line(comet["x"] - 45, comet["y"] + 32, comet["x"], comet["y"],
                           tags="comet", fill="#d9e7ff", width=2)
        canvas.create_oval(comet["x"] - 2, comet["y"] - 2, comet["x"] + 2, comet["y"] + 2,
                           tags="comet", fill="#ffffff", outline="")
