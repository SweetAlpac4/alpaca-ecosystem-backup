"""Light, weather and brief sky events for the pixel harbour."""

from dataclasses import replace
import math
import os
from random import Random


def blend(a, b, amount):
    return sum(round((a >> n & 255) * (1 - amount) + (b >> n & 255) * amount) << n
               for n in (16, 8, 0))


def moon_angle(timestamp):
    """Approximate lunar elongation in radians, with new moon at zero.

    Leading longitude terms from Meeus, Astronomical Algorithms, ch. 47.
    Time is measured from J2000, independent of the terminal time zone.
    """
    days = timestamp / 86400 - 10957.5
    d = math.radians(297.85019 + 12.19074912*days)
    sun = math.radians(357.52911 + .98560028*days)
    moon = math.radians(134.96340 + 13.06499295*days)
    correction = (6.289*math.sin(moon) - 2.1*math.sin(sun)
                  + 1.274*math.sin(2*d-moon) + .658*math.sin(2*d)
                  + .214*math.sin(2*moon))
    return (d + math.radians(correction)) % math.tau


def celebration(date, minute):
    """Fireworks either side of midnight and on optional local celebration dates."""
    if (date == "31-12" and minute >= 1430) or (date == "01-01" and minute < 15):
        return True
    dates = os.getenv("PINFETCH_FIREWORKS_DATES", "").split(",")
    return minute >= 19*60 and any(date == item.strip() for item in dates)


COVER = {"berawan": .33, "gerimis": .54, "hujan": .75, "badai": .92,
         "kabut": .68, "salju": .63}
RAIN = ("gerimis", "hujan", "badai")


def overcast(light, kind):
    amount = COVER.get(kind, 0)
    if not amount:
        return light
    day = light.daylight
    top = blend(0x171931, 0x354C71, day)
    bottom = blend(0x716891, 0xADC0D4, day)
    if kind in ("salju", "kabut"):
        top = blend(top, bottom, .68)
    sky = tuple(blend(c, blend(top, bottom, i / 5), amount)
                for i, c in enumerate(light.sky))
    return replace(light, sky=sky, clouds=blend(light.clouds, bottom, amount),
                   ridge=blend(light.ridge, sky[3], amount),
                   snow=blend(light.snow, sky[4], amount),
                   water=blend(light.water, sky[2], amount),
                   depth=blend(light.depth, top, amount * .45),
                   daylight=day * (1 - .47*amount))


def plane(grid, horizon, elapsed, demo):
    """A distant airliner with a short contrail and pulsing wingtip."""
    width = len(horizon)
    if demo:
        progress = (elapsed - 3) / 8
        reverse = False
    else:
        flight, t = divmod(elapsed, 87)
        progress = (t - 5) / 25
        reverse = int(flight) % 2
    if not 0 <= progress < 1:
        return
    start = round(progress * (width + 16)) - 16
    y = max(2, round(len(grid) * (.135 - progress*.07)))
    colors = {"#": 0xEFE5DE, "w": 0xB7AED4, "r": 0xF75B79,
              "*": 0xFF304C if int(elapsed*3) % 4 == 0 else 0x864464}
    shape = ("..........w.....", ".......r...ww...", ".......#########",
             "........w..ww...", "..........*.....")
    for dy, line in enumerate(shape, -2):
        for i, token in enumerate(line):
            x = width - 1 - start - i if reverse else start + i
            if 0 <= x < width and y + dy < horizon[x]:
                if token in colors:
                    grid[y+dy][x] = colors[token]
                elif not dy and i < 6:
                    grid[y][x] = blend(grid[y][x], 0xFFF4E9, (i + 1) * .073)


def meteor(grid, horizon, elapsed, seed, demo):
    # The seed belongs to the whole session, even across resizes or clock ticks.
    cycle, t = divmod(elapsed, 120)
    r = Random(seed + int(cycle))
    age = t - (22 if demo else r.uniform(7, 110))
    if not 0 <= age < 1.67:
        return
    width, height = len(horizon), len(grid)
    length = min(32, width // 3)
    x0 = round(width * r.uniform(.50, .86))
    y0 = max(1, round(height * r.uniform(.03, .08)))
    head = round(age * length)
    for i in range(max(0, head - 14), min(length, head + 1)):
        x, y = x0 - i, y0 + i // 3
        if y < horizon[x]:
            glow = 1 - (head-i)/15
            grid[y][x] = blend(grid[y][x], 0xFFF8D8 if i == head else 0x9ADAF3, glow)


def fireworks(grid, horizon, shore, seconds):
    """Staggered rockets, each followed by a fading ring of falling sparks."""
    w, h = len(horizon), len(grid)
    colors = (0xFF88A2, 0xFFD381, 0x89EBD8, 0xD3ADFF)
    burst = int(seconds / 1.45)
    for n in (burst-1, burst):
        age = seconds - n*1.45
        if n < 0 or age >= 2.55:
            continue
        cx = round(w * (.43, .81, .14, .54)[n % 4])
        cy = round(h * (.20, .27, .22, .16)[n % 4])
        color = colors[n % 4]
        if age < .5:
            y = cy + round((shore - cy) * (1 - age*2)**2)
            for i in range(4):
                if y+i < horizon[cx]:
                    grid[y+i][cx] = blend(grid[y+i][cx], 0xFFF6CA, 1 - i*.24)
            continue
        t = (age - .5) / 2.05
        radius = min(w*.14, h*.175) * (1 - (1-t)**3)
        for i in range(22):
            a = i * math.tau/22 + n*.4
            dist = radius * (.67 if i % 2 else 1)
            tint = blend(color, 0xFFFAED, max(0, 1 - 3*t) if i % 3 else .54)
            for trail in (2, 1, 0):
                r = max(0, dist-trail)
                x = cx + round(r*math.cos(a))
                y = cy + round(r*math.sin(a) + h*.125*t*t)
                if 0 <= x < w and 0 <= y < horizon[x]:
                    grid[y][x] = blend(grid[y][x], tint, (1-t*t)*(.55**trail))
        for dy in range(0, max(2, h//20), 2):
            x = cx + (int(6*seconds) + dy) % 5 - 2
            for i in range(3):
                row = grid[shore + dy]
                row[x+i] = blend(row[x+i], color, .48*(1-t))


def lightning(grid, horizon, elapsed, seed, demo):
    cycle, t = divmod(elapsed, 23)
    r = Random(seed + int(cycle))
    age = t - (13.5 if demo else r.uniform(2, 17))
    if not 0 <= age < .50:
        return
    w = len(horizon)
    x = r.randrange(w // 3, w * 4 // 5)
    strength = 1 - age * 1.8
    for y in range(1, len(grid)//2):
        x = max(2, min(w-3, x + r.choice((-1, -1, 0, 1))))
        if y >= horizon[x]:
            break
        for dx in (-1, 0, 1):
            if y < horizon[x+dx]:
                grid[y][x+dx] = blend(grid[y][x+dx], 0xE8EDFF, strength*(.3 if dx else 1))
        if y == 5:
            for i in range(1, 7):
                if x+i < w and y+i < horizon[x+i]:
                    grid[y+i][x+i] = blend(grid[y+i][x+i], 0xC8CCFF, strength*.6)


def drops(w, h, kind):
    """A fixed set of particles keeps the rain continuous at a minute boundary."""
    density = {"gerimis": 94, "hujan": 52, "badai": 34, "salju": 80}.get(kind)
    if not density:
        return []
    r = Random(235)
    return [(r.randrange(w), r.randrange(h), r.randrange(3))
            for _ in range(min(480, w*h//density))]


def precipitation(grid, particles, kind, seconds, shore, rail):
    h, w = len(grid), len(grid[0])
    for x, y, layer in particles:
        if kind == "salju":
            y = (y + int(seconds*(2+layer))) % h
            x = (x + round(math.sin(seconds+x)*2)) % w
            grid[y][x] = blend(grid[y][x], 0xFCFFFF, .5+.22*layer)
            continue
        step = int(seconds * (9+layer*5))
        y = (y + step) % h
        x = (x - step//4) % w
        alpha = (.18 if kind == "gerimis" else .27) + layer*.095
        grid[y][x] = blend(grid[y][x], 0xC7E5FF, alpha)
        if kind != "gerimis" and y:
            xx = (x + (step%4 == 0)) % w
            grid[y-1][xx] = blend(grid[y-1][xx], 0xAAC6E9, alpha*.6)
        if shore <= y < rail and step % 6 == 0:
            grid[y][(x+1)%w] = grid[y][x]
