"""Pinfetch's harbour through the day. Each terminal cell holds two pixels."""

from dataclasses import dataclass
from datetime import datetime
import math
import os
from random import Random
import select
import signal
import sys
import time

import city_life
import city_sky
from city_sky import blend
from city_weather import Weather

INK, DEEP = 0x111329, 0x1B1B38
PINK, LAMP = 0xFB849E, 0xFFDAA6
FPS = 6
DEMO_SECONDS = 36
FIRST_TRAIN = 7*60
PREVIEWS = {"pagi": 7*60, "siang": 12*60, "sore": 17*60+15, "malam": 21*60,
            "kapal": 5*60+30, "hujan": 18*60+20, "badai": 22*60,
            "bulan": 0, "kembang-api": 0}


def scene_minute(mode, elapsed):
    if mode in ("siklus", "demo"):
        return (5*60 + int(elapsed * 1440 / DEMO_SECONDS)) % 1440
    if mode in PREVIEWS:
        return PREVIEWS[mode]
    now = time.localtime()
    return 60 * now.tm_hour + now.tm_min


def preview_weather(mode, elapsed):
    if mode == "demo":
        t = elapsed % DEMO_SECONDS
        if 10 <= t < 16:
            return ("berawan", "gerimis", "hujan", "badai", "hujan", "berawan")[int(t)-10]
    return mode if mode in city_sky.RAIN else None


def apartment_light(x, y, minute):
    # A stable household schedule keeps the same windows dark across midnight.
    household = ((x * 953 + y * 313 + x*y * 17) * 747796405) & 0xffffffff
    if household % 7 == 0:
        return 1
    bedtime = 21*60 + (household >> 8) % 180
    wake = 4*60 + (household >> 16) % 120
    return max(0., min(1., (minute-wake)/6, (bedtime-minute)/6))


@dataclass(frozen=True)
class Light:
    sky: tuple
    ridge: int
    snow: int
    clouds: int
    water: int
    depth: int
    daylight: float


NIGHT = Light((0x161831, 0x282755, 0x504283, 0x9665A1, 0xED8C9E, 0xFFB799),
              0x835E95, 0xEFAAC8, 0xD286AD, 0x594880, 0x171A38, 0)
DAWN = Light((0x46477F, 0x8076AD, 0xC286B4, 0xF7A6A1, 0xFFCD9A, 0xFFDFBC),
             0xA37699, 0xFFD0AC, 0xF9A8BC, 0xAD7295, 0x3F3A66, .35)
MORNING = Light((0x4F75AD, 0x809EC9, 0xBEBDD2, 0xFFCAAF, 0xFFE1AD, 0xFFF0C4),
                0x9485AC, 0xFFF0CC, 0xFFE1CD, 0x93A8C7, 0x384C7D, .86)
DAY = Light((0x34649F, 0x4F8BC5, 0x77B8DB, 0x9ED5E1, 0xD0E9E6, 0xFBE7CC),
            0x7196BA, 0xEDF8EF, 0xE9F6F8, 0x66B3C9, 0x23406D, 1)
SUNSET = Light((0x473978, 0x905489, 0xDF697F, 0xFF9866, 0xFFD17D, 0xFFDDAB),
               0x96547B, 0xFFA881, 0xFF916D, 0xD46E79, 0x3D2958, .44)
TIMELINE = (
    (0, NIGHT), (5*60, NIGHT), (5*60+50, DAWN), (7*60, MORNING),
    (10*60, DAY), (15*60, DAY), (17*60+15, SUNSET), (19*60, NIGHT),
    (1440, NIGHT),
)


def light_at(minute):
    for (start, a), (end, b) in zip(TIMELINE, TIMELINE[1:]):
        if start <= minute < end:
            if a == b:
                return a
            t = (minute - start) / (end - start)
            t = t*t*(3 - 2*t)
            return Light(tuple(blend(x, y, t) for x, y in zip(a.sky, b.sky)),
                         blend(a.ridge, b.ridge, t), blend(a.snow, b.snow, t),
                         blend(a.clouds, b.clouds, t), blend(a.water, b.water, t),
                         blend(a.depth, b.depth, t), a.daylight + (b.daylight - a.daylight)*t)
    raise ValueError("Expected a local minute of the day")


def rect(pixels, x, y, w, h, color):
    left, right = max(0, x), min(len(pixels[0]), x + w)
    if left < right:
        fill = [color] * (right - left)
        for row in range(max(0, y), min(len(pixels), y + h)):
            pixels[row][left:right] = fill


class Bay:
    def __init__(self, width, height, minute=None, *, weather=None, mode="auto",
                 elapsed=0, seed=0, timestamp=None):
        self.w, self.h = width, height
        self.minute = scene_minute("auto", 0) if minute is None else minute
        self.mode, self.seed, self.weather = mode, seed, weather
        self.cover = city_sky.COVER.get(weather, 0)
        self.rain = weather in city_sky.RAIN
        self.drops = city_sky.drops(width, height, weather)
        self.light = city_sky.overcast(light_at(self.minute), weather)
        self.day = self.light.daylight
        if timestamp is None:
            timestamp = time.time()
        self.celebrate = mode == "kembang-api" or (mode == "auto" and
            city_sky.celebration(datetime.fromtimestamp(timestamp).strftime("%d-%m"), self.minute))
        if mode == "bulan":
            self.angle = math.tau * ((elapsed / 12 + .125) % 1)
        elif mode == "demo":
            # Run a lunar month between dusk and the following sunrise.
            self.angle = math.tau * (((elapsed - 19) % DEMO_SECONDS) / 19)
        else:
            self.angle = city_sky.moon_angle(timestamp)
        self.random = Random(411)
        self.shore = round(height * .64)
        self.rail = round(height * .84)
        # The sun and moon pass behind the skyline at either end of their arcs.
        hour = self.minute // 60
        self.sun = 6 <= hour < 18
        phase = (hour - 5)/13 if self.sun else ((hour - 17) % 24)/14
        rise = math.sin(math.pi * phase)
        self.disc_x = round(width * (.35 + .50*phase + (.04 if self.sun else .09)*rise))
        self.disc_y = round(height * (.60 - (.44 if self.sun else .39)*rise**.72))
        since_rise = (self.minute - 6*60) % (12*60)
        self.glint = min(1., since_rise / 20, (12*60 - since_rise) / 20) * (1-self.cover)
        self.beam = self.glint * (1 if self.sun else (1-math.cos(self.angle))*.5)
        self.stars, self.windows, self.ripples = [], [], []
        self.sky()
        sky = [row[:] for row in self.base[:self.shore]]
        self.skyline()
        self.horizon = [next((y for y in range(self.shore) if self.base[y][x] != sky[y][x]),
                             self.shore) for x in range(width)]
        self.water()
        self.bridge()
        self.train = train_cars(self.day) if self.minute >= FIRST_TRAIN else None

    def sky(self):
        w, h, r = self.w, self.h, self.random
        colors = self.light.sky
        self.base = []
        shades = []
        for y in range(h):
            p = min(4.99, 4.55 * y / self.shore)
            shade = blend(colors[int(p)], colors[int(p) + 1], p % 1)
            shades.append(shade)
            self.base.append([shade] * w)
        sky = self.base
        # Keep the random sequence identical at every hour so buildings stay put.
        stars = max(0., 1 - 2*self.day) * max(0., 1-self.cover*2)
        for _ in range(w * self.shore // 87):
            x, y = r.randrange(w), r.randrange(max(1, self.shore * 2 // 3))
            color = r.choice([0x8C80BA, 0xB5AFD8, 0x8577AB, 0xF0CFD7])
            phase = r.randrange(28)
            if stars:
                sky[y][x] = blend(sky[y][x], color, stars)
                self.stars.append((x, y, sky[y][x], phase))
        for x, y in [(w // 8, h // 6), (w // 2, h // 4), (w * 9 // 10, h // 10)]:
            for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                color = 0x827CBA if dx or dy else 0xFFF0D6
                sky[y+dy][x+dx] = blend(sky[y+dy][x+dx], color, stars)

        cx, cy = self.disc_x, self.disc_y
        edge = 0xFFE29B if self.sun else 0xFFDCBA
        center = 0xFFFACF if self.sun else 0xFFF2D5
        halo = 0xFFEDAA if self.sun else 0xF7A7AD
        radius = max(2, min(round(h * .096), w // 9))
        for y in range(max(0, cy - 2*radius), min(self.shore, cy + 2*radius + 1)):
            for x in range(max(0, cx - radius*2), min(w, cx + radius*2+1)):
                dx, dy = x-cx, y-cy
                d = math.hypot(dx, dy)
                if d <= radius + .15:
                    tone = edge if d > radius-.6 or dy > radius*.55 else center
                    if not self.sun:
                        # Shade a sphere with a distant sun. The fractional rim
                        # keeps the bright side from forming a ring at new moon.
                        z = math.sqrt(max(0, (radius+.25)**2 - d*d))
                        if dx*math.sin(self.angle) <= z*math.cos(self.angle):
                            tone = blend(shades[y], colors[0], .21)
                        elif (dx-radius*.4)**2 + (dy+radius*.4)**2 < radius**2*.075:
                            tone = 0xFFE6C5
                    sky[y][x] = blend(sky[y][x], tone, self.glint)
                elif d < 2 * radius:
                    sky[y][x] = blend(sky[y][x], halo, (.48 if self.sun else .24)*self.beam*(2-d/radius)**2)

        # Horizontal banks of cloud catch the last light along their lower edges.
        for px, py, length in [(-.05,.26,.21), (.39,.15,.16), (.71,.32,.34),
                               (.03,.40,.35), (.49,.43,.17), (.86,.20,.1)]:
            x, y, span = int(px*w), int(py*h), max(5, round(length*w))
            shade = blend(sky[y][0], self.light.clouds, .27 + .46*self.day)
            rect(sky, x, y, span, 1, shade)
            for _ in range(span // 3):
                start = x + r.randrange(span*2//3)
                thick = r.randint(1, max(1, round(h*.045)))
                rect(sky, start, y-thick, r.randint(2, span//3+1), thick, shade)
            rect(sky, x+span//4, y, span//2, 1, blend(shade, blend(0xFFC5C3, 0xFFF8DF, self.day), .3*(1-self.cover)))
            rect(sky, x-3, y+2, max(2, span//4), 1, shade)
        if self.cover:
            # Use a separate stream so the buildings stay put as clouds gather.
            clouds = Random(341)
            for i in range(round(self.cover*12)):
                x, y = clouds.randrange(-w//5, w), clouds.randrange(2, h//3)
                span = clouds.randrange(w//6, w//2)
                shade = blend(sky[y][0], self.light.clouds, .23)
                rect(sky, x, y, span, 1, shade)
                rect(sky, x + span//4, y-1, span//2, 1, shade)

    def skyline(self):
        city, w, shore, r = self.base, self.w, self.shore, self.random
        # A distant ridge behind the harbour.
        for x in range(w):
            peak = abs(x - .55*w)
            height = max(0, round(.36*shore - max(0, peak - 2)*.50 + r.random()))
            rect(city, x, shore-height, 1, height, self.light.ridge)
            if height > .295*shore:
                rect(city, x, shore-height, 1, r.choice([1, 2]), self.light.snow)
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
                shade = blend(shade, self.light.sky[2], (.56 if far else .34)*self.day)
                rect(city, x, y, width, height, shade)
                rim = blend(0xD186AE, self.light.sky[4], self.day)
                rect(city, x, y, 1, height, blend(shade, rim, .19 + .16*self.day))
                if r.random() < .65:
                    rect(city, x+1, y-1, width//2, 1, shade)
                if height > 7 and r.random() < .36:
                    rect(city, x+1, y-3, 1, 3, shade)
                    rect(city, x+1, y-3, 1, 1, blend(PINK, shade, self.day))
                light = r.choice([0xFFC39F, 0xBB91D2, 0x83CBE5, 0xF095A4])
                for yy in range(y+1, shore-1, 2):
                    for xx in range(x+1, x+width, 2):
                        if 0 <= xx < w and r.random() < .43:
                            strength = .45 if far else r.choice([.5, .8, 1])
                            level = apartment_light(xx, yy, self.minute)
                            glow = blend(shade, light, strength * (1 - .92*self.day) * level)
                            city[yy][xx] = glow
                            if not far and r.random() < .20:
                                self.windows.append((xx, yy, glow, shade, r.randrange(18)))
                x += width + r.randrange(2)
        self.tower(round(w*.28), round(shore*.18))
        quay = blend(DEEP, 0x495D88, self.day)
        rect(city, 0, shore-2, w, 2, quay)
        for x in range(1,w,3):
            light = r.choice([0x906398, 0xED9B9D, 0x466096, 0xFFCF97])
            city[shore-2][x] = blend(light, quay, .9*self.day)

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
            rect(grid, x-width//2, y, width, 1, blend(LAMP, 0x7696BB, self.day))
        grid[top][x] = PINK
        self.beacon = x, top

    def water(self):
        r, shore = self.random, self.shore
        lamps = self.base[shore-2]
        for y in range(shore, self.h):
            p = (y-shore) / (self.h-shore)
            shade = blend(self.light.water, self.light.depth, p**.65)
            self.base[y] = [shade] * self.w
            if self.rain:
                # Longer reflections of the quay lights on the rain-dark water.
                for x in range(1, self.w, 6):
                    dx = (x + 2*y) % 5 // 2
                    rect(self.base, x+dx-1, y, dx+1, 1, blend(shade, lamps[x], .52*(1-p)))
            for x in range(self.w):
                if r.random() < .26:
                    glow = blend(self.base[shore-2][x], self.light.sky[2], self.day)
                    color = blend(shade, glow, r.uniform(.15, .54) * (1-p*.6))
                    self.ripples.append((x, y, r.choice((1,2,3)), color, r.randrange(14)))
            x = self.disc_x + r.randint(-2,2)
            reflection = 0xFFF3B8 if self.sun else 0xFFCCA8
            color = blend(shade, reflection, r.uniform(.38,.83)*self.beam)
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
        if self.rain:
            for x in range(1, w, 3):
                color = b[self.shore-2][x]
                b[y][x] = blend(0x626491, color, .68)
                b[y][x-1] = blend(0x626491, color, .33)

    def frame(self, seconds, *, demo=False):
        grid = [row[:] for row in self.base]
        showcase = self.mode == "demo"
        t = seconds % DEMO_SECONDS if demo else seconds
        for x, y, color, phase in self.stars:
            if grid[y][x] == color and (int(seconds*2)+phase) % 28 < 3:
                grid[y][x] = blend(color, 0xFFEED6, .6*(1 - 2*self.day)*(1-self.cover))
        for x, y, light, shade, phase in self.windows:
            if grid[y][x] == light and (int(seconds)+phase) % 18 < 4:
                grid[y][x] = shade
        if int(seconds*2) % 4 == 0:
            x, y = self.beacon
            grid[y][x] = blend(0xFFE9D9, PINK, self.day)
        for x, y, length, color, phase in self.ripples:
            if self.rail <= y < self.rail+4:
                continue
            shift = (int(seconds*2)+phase) % 14
            if shift < 10:
                start = x - length//2 + (shift//3 - 1)
                for xx in range(max(0,start), min(self.w,start+length)):
                    if grid[y][xx] not in (INK, 0x302645):
                        grid[y][xx] = color
        if self.weather == "badai":
            city_sky.lightning(grid, self.horizon, t, self.seed, showcase)
        if self.celebrate or (showcase and 27.5 <= t < 34):
            city_sky.fireworks(grid, self.horizon, self.shore, t-27.5 if showcase else t)
        elif self.cover < .5:
            city_sky.plane(grid, self.horizon, t, showcase)
            if not self.sun and self.day < .2:
                city_sky.meteor(grid, self.horizon, t, self.seed, showcase)
        city_life.boat(grid, t, self.day, self.minute, self.shore, self.rail, demo=demo)
        if self.train is not None:
            self.draw_train(grid, t, demo)
        city_life.rooftop(grid, t, self.day, demo=demo, rainy=self.rain)
        if self.drops:
            city_sky.precipitation(grid, self.drops, self.weather, t, self.shore, self.rail)
        return grid

    def draw_train(self, grid, seconds, demo):
        length = len(self.train[0])
        if demo:
            # Fit one whole crossing in the compressed timetable.
            progress = (self.minute - FIRST_TRAIN) / (1440 - FIRST_TRAIN)
            front = round(progress * (self.w + length + 5))
        else:
            front = (int(seconds*FPS) + self.w//4) % (self.w + length + 46)
        left = front - length
        for dx in range(6):
            if front + dx < self.w:
                line = grid[self.rail-3]
                line[front+dx] = blend(line[front+dx], LAMP, (6-dx)*.085*(1-self.day))
        for dy, row in enumerate(self.train):
            for x in range(max(0,left), min(front,self.w)):
                pixel = row[x-left]
                if pixel:
                    grid[self.rail-len(self.train)+dy][x] = pixel


def train_cars(daylight=0):
    colors = {'.': 0, 'o': INK, 'r': 0xE65F80, 's': 0x9496BC, 'w': 0xDDD5D4,
              'd': 0x292941, 'l': blend(0xFFC57A, 0x6082A3, daylight),
              'a': blend(0xFFEDC0, 0x8FB4CC, daylight), 'h': blend(0xFFFFE5, 0xA3BACE, daylight)}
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


def run(mode="auto"):
    # ZLE already owns the terminal in noncanonical mode. Watch for input
    # without reading it so the original key (including paste) reaches Zsh.
    if not os.isatty(0) or not os.isatty(1) or select.select([0], [], [], 0)[0]:
        return
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGTSTP):
        signal.signal(sig, signal.default_int_handler)
    started = time.monotonic()
    weather = Weather() if mode == "auto" else None
    seed = time.time_ns()
    previous = size = scene = None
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
                scene = None
                previous = None
            elapsed = now - started
            minute = scene_minute(mode, elapsed)
            condition = weather.current() if weather else preview_weather(mode, elapsed)
            if (scene is None or minute != scene.minute or condition != scene.weather
                    or mode == "bulan"):
                scene = Bay(size.columns, size.lines*2, minute, weather=condition,
                            mode=mode, elapsed=elapsed, seed=seed)
            grid = scene.frame(elapsed, demo=mode in ("siklus", "demo"))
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
        run(sys.argv[1] if len(sys.argv) > 1 else "auto")
    except (KeyboardInterrupt, OSError):
        pass
