"""Moonlit bay for Pinfetch. Each terminal cell holds two square pixels."""

import math
import os
from random import Random
import select
import signal
import sys
import time

INK, DEEP = 0x111329, 0x1B1B38
PINK, LAMP = 0xFB849E, 0xFFDAA6
FPS = 6


def blend(a, b, amount):
    return sum(round((a >> n & 255) * (1 - amount) + (b >> n & 255) * amount) << n
               for n in (16, 8, 0))


def rect(pixels, x, y, w, h, color):
    left, right = max(0, x), min(len(pixels[0]), x + w)
    if left < right:
        fill = [color] * (right - left)
        for row in range(max(0, y), min(len(pixels), y + h)):
            pixels[row][left:right] = fill


class Bay:
    def __init__(self, width, height):
        self.w, self.h = width, height
        self.random = Random(411)
        self.shore = round(height * .64)
        self.rail = round(height * .84)
        self.moon = round(width * .69)
        self.stars, self.windows, self.ripples = [], [], []
        self.sky()
        self.skyline()
        self.water()
        self.bridge()
        self.train = train_cars()

    def sky(self):
        w, h, r = self.w, self.h, self.random
        colors = [0x161831, 0x282755, 0x504283, 0x9665A1, 0xED8C9E, 0xFFB799]
        self.base = []
        for y in range(h):
            p = min(4.99, 4.55 * y / self.shore)
            shade = blend(colors[int(p)], colors[int(p) + 1], p % 1)
            self.base.append([shade] * w)
        sky = self.base
        for _ in range(w * self.shore // 87):
            x, y = r.randrange(w), r.randrange(max(1, self.shore * 2 // 3))
            color = r.choice([0x8C80BA, 0xB5AFD8, 0x8577AB, 0xF0CFD7])
            sky[y][x] = color
            self.stars.append((x, y, color, r.randrange(28)))
        for x, y in [(w // 8, h // 6), (w // 2, h // 4), (w * 9 // 10, h // 10)]:
            rect(sky, x-1, y, 3, 1, 0x827CBA)
            rect(sky, x, y-1, 1, 3, 0x827CBA)
            sky[y][x] = 0xFFF0D6

        cy = round(h * .21)
        radius = max(2, min(round(h * .096), w // 9))
        for y in range(min(self.shore, cy + 2 * radius + 1)):
            for x in range(max(0, self.moon - radius*2), min(w, self.moon + radius*2+1)):
                dx, dy = x-self.moon, y-cy
                d = math.hypot(dx, dy)
                if d <= radius + .15:
                    sky[y][x] = 0xFFDCBA if d > radius-.6 or dy > radius*.55 else 0xFFF2D5
                    if (dx-radius*.4)**2 + (dy+radius*.4)**2 < radius**2*.075:
                        sky[y][x] = 0xFFE6C5
                elif d < 2 * radius:
                    sky[y][x] = blend(sky[y][x], 0xF7A7AD, .24 * (2 - d/radius)**2)

        # Horizontal banks of cloud catch the last light along their lower edges.
        for px, py, length in [(-.05,.26,.21), (.39,.15,.16), (.71,.32,.34),
                               (.03,.40,.35), (.49,.43,.17), (.86,.20,.1)]:
            x, y, span = int(px*w), int(py*h), max(5, round(length*w))
            shade = blend(sky[y][0], 0xD286AD, .27)
            rect(sky, x, y, span, 1, shade)
            for _ in range(span // 3):
                start = x + r.randrange(span*2//3)
                thick = r.randint(1, max(1, round(h*.045)))
                rect(sky, start, y-thick, r.randint(2, span//3+1), thick, shade)
            rect(sky, x+span//4, y, span//2, 1, blend(shade, 0xFFC5C3, .3))
            rect(sky, x-3, y+2, max(2, span//4), 1, shade)

    def skyline(self):
        city, w, shore, r = self.base, self.w, self.shore, self.random
        # A distant ridge behind the harbour.
        for x in range(w):
            peak = abs(x - .55*w)
            height = max(0, round(.36*shore - max(0, peak - 2)*.50 + r.random()))
            rect(city, x, shore-height, 1, height, 0x835E95)
            if height > .295*shore:
                rect(city, x, shore-height, 1, r.choice([1, 2]), 0xEFAAC8)
        for far in (True, False):
            x = -1
            while x < w:
                width = r.randint(2, 4) if far else r.randint(3, 7)
                side = min(1, abs(x / w - .59) * 2)
                height = round(shore * (.10 + side * r.uniform(.17, .51)))
                if not far:
                    height = max(2, round(height * .78))
                y = shore-height
                shade = r.choice([0x594C83, 0x655387, 0x785A90] if far else
                                 [0x252446, 0x312C56, 0x373360, 0x403665])
                rect(city, x, y, width, height, shade)
                rect(city, x, y, 1, height, blend(shade, 0xD186AE, .19))
                if r.random() < .65:
                    rect(city, x+1, y-1, width//2, 1, shade)
                if height > 7 and r.random() < .36:
                    rect(city, x+1, y-3, 1, 3, shade)
                    rect(city, x+1, y-3, 1, 1, PINK)
                light = r.choice([0xFFC39F, 0xBB91D2, 0x83CBE5, 0xF095A4])
                for yy in range(y+1, shore-1, 2):
                    for xx in range(x+1, x+width, 2):
                        if 0 <= xx < w and r.random() < .43:
                            glow = blend(shade, light, .45 if far else r.choice([.5,.8,1]))
                            city[yy][xx] = glow
                            if not far and r.random() < .20:
                                self.windows.append((xx, yy, glow, shade, r.randrange(18)))
                x += width + r.randrange(2)
        self.tower(round(w*.28), round(shore*.18))
        rect(city, 0, shore-2, w, 2, DEEP)
        for x in range(1,w,3):
            city[shore-2][x] = r.choice([0x906398, 0xED9B9D, 0x466096, 0xFFCF97])

    def tower(self, x, top):
        grid = self.base
        height = self.shore - 2 - top
        a, b = top + round(.32*height), top + round(.59*height)
        for y in range(top, self.shore-2):
            half = round(1 + 4 * ((y-b) / (self.shore-2-b))**2) if y >= b else int(y >= a)
            rect(grid, x-half, y, 1, 1, 0xF87C81)
            rect(grid, x+half, y, 1, 1, 0xC94768)
            if y < a and (y-top) % 3 == 0:
                grid[y][x] = 0xFFF0CE
            if half and (y-b) % 3 == 0:
                rect(grid, x-half, y, 2*half+1, 1, 0xEB6C72)
            elif half:
                rect(grid, x-half+1, y, 1, 1, 0xFFC190)
                rect(grid, x+half-1, y, 1, 1, 0xFF9068)
        for y, width in [(a,3),(b,7)]:
            rect(grid, x-width//2, y-1, width, 3, 0x512A50)
            rect(grid, x-width//2, y, width, 1, LAMP)
        grid[top][x] = PINK
        self.beacon = x, top

    def water(self):
        r, shore = self.random, self.shore
        for y in range(shore, self.h):
            p = (y-shore) / (self.h-shore)
            shade = blend(0x594880, 0x171A38, p**.65)
            self.base[y] = [shade] * self.w
            for x in range(self.w):
                if r.random() < .26:
                    glow = self.base[shore-2][x]
                    color = blend(shade, glow, r.uniform(.15, .54) * (1-p*.6))
                    self.ripples.append((x, y, r.choice((1,2,3)), color, r.randrange(14)))
            x = self.moon + r.randint(-2,2)
            color = blend(shade, 0xFFCCA8, r.uniform(.38,.83))
            self.ripples.append((x, y, r.randint(2,6), color, r.randrange(14)))

    def bridge(self):
        b, w, y = self.base, self.w, self.rail
        rect(b, 0, y, w, 3, INK)
        rect(b, 0, y, w, 1, 0x816186)
        for x in range(8,w+4,26):
            rect(b, x-2, y+3, 7, 1, INK)
            rect(b, x, y+4, 3, self.h-y, INK)
        for x in range(w):
            if x % 6 in (1,5):
                b[y+1][x] = 0x363053
        # Overhead contact wire and support arms, behind the passing cars.
        rect(b, 0, y-8, w, 1, 0x302645)
        for x in range(6,w,39):
            rect(b, x, y-10, 1, 10, INK)
            rect(b, x-2, y-9, 5, 1, INK)

    def frame(self, seconds):
        grid = [row[:] for row in self.base]
        for x, y, color, phase in self.stars:
            if grid[y][x] == color and (int(seconds*2)+phase) % 28 < 3:
                grid[y][x] = blend(color, 0xFFEED6, .6)
        for x, y, light, shade, phase in self.windows:
            if grid[y][x] == light and (int(seconds)+phase) % 18 < 4:
                grid[y][x] = shade
        if int(seconds*2) % 4 == 0:
            x, y = self.beacon
            grid[y][x] = 0xFFE9D9
        for x, y, length, color, phase in self.ripples:
            if self.rail <= y < self.rail+4:
                continue
            shift = (int(seconds*2)+phase) % 14
            if shift < 10:
                start = x - length//2 + (shift//3 - 1)
                for xx in range(max(0,start), min(self.w,start+length)):
                    if grid[y][xx] not in (INK, 0x302645):
                        grid[y][xx] = color
        # One pixel per frame. Start with the first carriage already in view.
        length = len(self.train[0])
        front = (int(seconds*FPS) + self.w//4) % (self.w + length + 46)
        left = front - length
        for dx in range(6):
            if front + dx < self.w:
                line = grid[self.rail-3]
                line[front+dx] = blend(line[front+dx], LAMP, (6-dx)*.085)
        for dy, row in enumerate(self.train):
            for x in range(max(0,left), min(front,self.w)):
                pixel = row[x-left]
                if pixel:
                    grid[self.rail-len(self.train)+dy][x] = pixel
        return grid


def train_cars():
    colors = {'.': 0, 'o': INK, 'r': 0xE65F80, 's': 0x9496BC, 'w': 0xDDD5D4,
              'd': 0x292941, 'l': 0xFFC57A, 'a': 0xFFEDC0, 'h': 0xFFFFE5}
    car = (
        '...ssss.....sss....',
        '.wwwwwwwwwwwwwwwww.',
        'wdddddddddddddddddw',
        'wdldaaadlddaaaddldw',
        'wslslllsllslllsllsw',
        'rrrrrrrrrrrrrrrrrrr',
        '.ooodddddddddddooo.',
    )
    cars = [[colors[p] for p in '.'.join([row]*3)] for row in car]
    for row, nose in enumerate(('...', 'w..', 'dd.', 'dad', 'ssh', 'rrr', 'oo.')):
        cars[row][-3:] = [colors[p] for p in nose]
    cars[4][0] = PINK
    cars[4][5] = cars[4][32] = cars[4][45] = 0x935770
    return cars


def paint(grid, previous):
    """Only send cells that have changed since the last frame."""
    out = []
    fg = bg = None
    for y in range(0, len(grid), 2):
        upper, lower = grid[y:y+2]
        if previous and upper == previous[y] and lower == previous[y+1]:
            continue
        move = True
        for x, (top, bottom) in enumerate(zip(upper, lower)):
            if previous and previous[y][x] == top and previous[y+1][x] == bottom:
                move = True
                continue
            if move:
                out.append(f"\033[{y//2+1};{x+1}H")
                move = False
            if bottom != bg:
                bg = bottom
                out.append(f"\033[48;2;{bg>>16};{bg>>8&255};{bg&255}m")
            if top != bottom and top != fg:
                fg = top
                out.append(f"\033[38;2;{fg>>16};{fg>>8&255};{fg&255}m")
            out.append(" " if top == bottom else "▀")
    sys.stdout.write("".join(out))
    sys.stdout.flush()


def run():
    # ZLE already owns the terminal in noncanonical mode. Watch for input
    # without reading it so the original key (including paste) reaches Zsh.
    if not os.isatty(0) or not os.isatty(1) or select.select([0], [], [], 0)[0]:
        return
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGTSTP):
        signal.signal(sig, signal.default_int_handler)
    started = time.monotonic()
    previous = size = None
    try:
        while True:
            now = time.monotonic()
            new_size = os.get_terminal_size()
            if size != new_size:
                if new_size.columns < 44 or new_size.lines < 16:
                    return
                if size is None:
                    sys.stdout.write("\033[?1049h\033[?25l\033[0m")
                size = new_size
                scene = Bay(size.columns, size.lines*2)
                previous = None
            grid = scene.frame(now - started)
            paint(grid, previous)
            previous = grid
            if select.select([0], [], [], max(0, now + 1/FPS - time.monotonic()))[0]:
                return
    finally:
        if size is not None:
            sys.stdout.write("\033[0m\033[?1049l\033[?25h")
            sys.stdout.flush()


if __name__ == "__main__":
    try:
        run()
    except (KeyboardInterrupt, OSError):
        pass
