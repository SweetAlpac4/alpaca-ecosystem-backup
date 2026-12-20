"""Sonora's tabby, drawn two pixels per terminal cell."""

import curses
import os
import time

# Each ink has an xterm colour and a fallback for eight-colour terminals.
INK = {
    "#": (234, 0), "d": (60, 4), "v": (103, 5), "l": (183, 7),
    "r": (132, 5), "p": (211, 1), "s": (218, 7), "b": (210, 1),
    "a": (173, 1), "o": (215, 3), "g": (222, 3), "w": (230, 7),
    "t": (116, 6),
}

RADIO = (
    "   ###                     ####",
    " ##sss#####################ssss#",
    "#swwwwwwwwwwwwwwwwwwwwwwwwwwwwws#",
    "#wsppppppppprrrrrrrrrppppppppppr#",
    "#wpdd###ddpp#tttwwtg#ppdd###ddpr#",
    "#pd##vvv##dp#########pd##vvv##dr#",
    "#p#vlldddv#ppssssssspp#vlldddv#r#",
    "#p#vl###dv#pr#######rp#vl###dv#r#",
    "#p#vd#t#dd#pr#wt#tw#rp#vd#t#dd#r#",
    "#p#vd###dd#pr#ddddd#rp#vd###dd#r#",
    "#p#ddddddd#pr#vlllv#rp#ddddddd#r#",
    "#pr##ddd##rpr#######rpr##ddd##rr#",
    "#rprr###rrppppppppppppprr###rrpr#",
    "#rrrrrrrrrrrrrrrrrrrrrrrrrrrrrrr#",
    " ###############################",
    "   dddd                   dddd",
)

POCKET_RADIO = (
    " #######################",
    "#swwwwwwwwwwwwwwwwwwwwws#",
    "#wpdd###ddpppppppppppppr#",
    "#pd#vvvvd#dpr#########pr#",
    "#p#vl###dv#pr#ttwtggg#pr#",
    "#p#vd#t#dv#pr#########pr#",
    "#p#vd###dd#ppppppppppppr#",
    "#pr#ddddd#rpp#ww#p#ww#pr#",
    "#pprr###rrppp#vv#p#vv#pr#",
    "#rrrrrrrrrrrrrrrrrrrrrrr#",
    " #######################",
)

BACK = (
    "     ########",
    "  ###gggagggag#",
    " #gggooaaooaaog#",
    "#goooooaoooaooog#",
    "#goooooaoooooooog#",
    "#oooooooooooooooo#",
    "#oooooooooooooooo#",
    "#oooooooooooooooo#",
    "#oooooooooooooooo#",
    "#oooooaaaaaoooooa#",
    "#aaaaggggggaaaaa#",
    " ###############",
)

FACE = (
    "  ##         ##",
    " #wg#       #gw#",
    " #gbg#######gbg#",
    " #gbbgggagggbbg#",
    " #gogaaoaaogaog#",
    "#goooaooaooaooog#",
    "#goooooogoooooog#",
    "#aogooogwgooogoa#",
    "#og#gg#www#gg#go#",
    "#wbb##wwwww##bbw#",
    "#wbbww#w#w#wwbbw#",
    " #wwwww#w#wwwww#",
    "  #wwwwwwwwwww#",
    "   #ggwwwwwgg#",
    "    #########",
)

PAW = ("  ##", " #ggw#", "#wwwww#", "#wgwgw#", " #www#", "  ###")

TAIL = (
    "###",
    "ogo#",
    "oogo#",
    "aaao#",
    "#oag#",
    "#oog#",
    "#aao#",
    "#oaa#",
    "#ooog#",
    "#ooog#",
    " #ggg#",
    " #www#",
    " #www#",
    "  ###",
)

MOON = ("  wwg", " ww", "gw", "gw    w", "ggw  wg", " gwwwg", "  ggg")
SNOOZE = ("lllll", "   l", "  l", " l", "lllll")
KITTEN = (
    " ##       ##",
    "#go#######og#",
    "#gbgoaoaogbg#",
    "#goooaooooog#",
    "#gooogwgooog#",
    "#g##gwwwg##g#",
    "#wbbww#wwbbw#",
    " #wwwwwwwww#",
    "  #########",
)


HEADPHONES = (
    "   g           g",
    "   wg psssssp gw",
    "  pgpgpppppppgpgp",
    " p#gbbgggagggbbg#p",
    "sp#gooaooaooaoog#ps",
    "pp#goooogwgoooog#pp",
)
SING = (
    "ps#go##gwwwg##og#sp",
    "pr#wg##wwwww##gw#rp",
    " r#wbbww###wwbbw#r",
    "   #wwww#p#wwww#",
    "    #wwww#wwww#",
)
HAPPY = (
    "ps#go##gwwwg##og#sp",
    "pr#w#gg#www#gg#w#rp",
    " r#wbbw#w#w#wbbw#r",
    "   #wwww#w#wwww#",
    "    #wwwwwwwww#",
)
REST = (
    "ps#g#gg#www#gg#g#sp",
    "pr#wg##wwwww##gw#rp",
    " r#wbbw#w#w#wbbw#r",
    "   #wwww#w#wwww#",
    "    #wwwwwwwww#",
)
PEEK = ("ps#go##gwww#gg#g#sp", "pr#wg##wwwww##gw#rp") + REST[2:]
MITTEN = (" ggg", "#www#", "#wgw#", " ###")
HEART = (" p p", "psppp", "ppppp", " ppp", "  p")
NOTE = ("  tt", "  t t", "  t", "ttt", "tt")
RAINY_HEADPHONES = (
    "      lllllll",
    "   g lvdddddvl g",
    "  gggoooooooooggg",
    " v#gbbgggagggbbg#v",
    "lv#gooaooaooaoog#vl",
    "vv#goooogwgoooog#vv",
)
PENSIVE = (
    "lv#goo##www##oog#vl",
    "vd#w##gwwwwwg##w#dv",
    " d#wbtwwwwwwwtbw#d",
    "   #wwww###wwww#",
    "    #wwwwwwwww#",
)
EYES_SHUT = ("lv#gooogwwwgooog#vl", "vd#w####www####w#dv", *PENSIVE[2:])
BLACK_STAR = (
    "   w",
    "   l",
    "  l#l",
    "wl###lv",
    "  l#v",
    "   v",
    "   d",
)
TAPE = (
    "  lllllllllllll  ",
    " lwwwwwwwwwwwwwl ",
    " vpppppppppppppv ",
    " vdwwwdddddwwwdv ",
    " vdw#wddtddw#wdv ",
    " vdwwwdddddwwwdv ",
    " vvvv#lllll#vvvv ",
    "  ddd#######ddd  ",
)


def rainy_listener(paint, middle, rows, tick, playing):
    """Let the head settle on the paws and hold the rain still on pause."""
    bob = int(tick % 26 < 14)
    closed = not playing or tick % 37 in (29, 30, 31)
    if rows < 7:
        face = ("#g###www###g#", "#wtww###wwtw#")
        if closed:
            face = ("#g##gwwwg##g#", "#wtwww#wwwtw#")
        paint(middle - 6, bob, KITTEN[:5] + face + KITTEN[7:])
        return

    paint(middle - 9, 1 + bob, RAINY_HEADPHONES + (EYES_SHUT if closed else PENSIVE))
    paint(middle - 8, 10, MITTEN)
    paint(middle + 4, 10, MITTEN)
    paint(middle + 12, 1, BLACK_STAR)
    paint(middle + 12, 6, ("l" if tick % 18 < 7 else "d",))
    paint(middle + 18, 1, ("v" if tick % 18 < 10 else "w",))
    for x, phase in ((-18, 2), (-15, 6), (-12, 0)):
        y = (phase + (tick if playing else 0)) % 10
        if y < 7:
            paint(middle + x, y, ("v", "t"))


def listener(paint, width, rows, tick, playing):
    """The paws stay on the divider while the head sways between the controls."""
    middle = width // 2
    beat = tick % 8
    if playing:
        sway = (0, 1, 1, 1, 0, -1, -1, -1)[beat]
        bob = int(beat in (2, 3, 6, 7))
        expression = SING if tick % 16 < 9 else HAPPY
    else:
        sway = 0
        bob = int(tick % 21 < 10)
        expression = PEEK if tick % 39 in (32, 33, 34) else REST

    if rows < 7:
        kitten = KITTEN
        if playing and tick % 13 != 12:
            kitten = KITTEN[:4] + ("#go#ogwgo#og#", "#go#wwwww#og#", "#wbbw###wbbw#") + KITTEN[7:]
        paint(middle - 6 + sway, bob, kitten)
        return

    paint(middle - 9 + sway, 1 + bob, HEADPHONES + expression)
    paint(middle - 8, 10 - int(playing and beat == 2), MITTEN)
    paint(middle + 4, 10 - int(playing and beat == 6), MITTEN)
    if playing:
        paint(middle - 17, 2 - tick % 12 // 6, NOTE)
        paint(middle + 12, 2 - (tick + 6) % 12 // 6, NOTE)
    else:
        paint(middle + 12, 2 - tick % 18 // 9, HEART)
        if tick % 14 < 9:
            paint(middle - 15, 2 + bob, (" g", "gwg", " g"))
        else:
            paint(middle - 14, 3 + bob, ("w",))


def scene(width, rows, tick, status=None, *, rainy=False):
    pixels = [[" "] * width for _ in range(rows * 2)]

    def paint(x, y, sprite):
        for j, line in enumerate(sprite, y):
            if 0 <= j < len(pixels):
                for i, ink in enumerate(line, x):
                    if ink != " " and 0 <= i < width:
                        pixels[j][i] = ink

    if status is not None:
        if rainy:
            rainy_listener(paint, width // 2, rows, tick, status == "Playing")
        else:
            listener(paint, width, rows, tick, status == "Playing")
        return pixels

    def star(x, y, phase):
        sparkle = (tick + phase) % 20
        if sparkle < 4:
            paint(x - 1, y - 1, (" g", "gwg", " g"))
        elif sparkle < 15:
            paint(x, y, ("l",))

    def snooze(x, y):
        age = tick % 24
        if y >= len(SNOOZE) + 1 and age < 19:
            paint(x + age // 9, max(0, y - len(SNOOZE) - age // 6), SNOOZE)

    # A brief ear flick, independent of the cat's breathing.
    face = FACE
    if tick % 55 in (31, 32):
        face = ("             ##", " ####       #gw#", "#ggbg#######gbg#") + FACE[3:]

    if width < 39 or rows < 15:
        radio = width >= 25 and rows >= 13
        cat = face if width >= 17 and rows >= 8 else KITTEN
        x = (width - max(map(len, cat))) // 2
        y = rows * 2 - 25 if radio else (rows * 2 - len(cat)) // 2
        if radio:
            paint(x - 4, y + 14, POCKET_RADIO)
        paint(x, y, cat)
        if radio:
            paint(x - 1, y + 11, PAW)
            paint(x + 11, y + 11, PAW)
        if x >= 4:
            star(x - 3, y + 4, 0)
            star(width - x + 2, y + 8, 11)
        snooze(width // 2 - 3, y)
        return pixels

    x = (width - 39) // 2
    y = rows * 2 - 36
    if rows >= 17:
        paint(x + 28, 0, MOON)
        star(x + 19, 1, 4)
    star(x + 2, max(1, y + 6), 0)
    star(x + 22, max(1, y + 6), 8)
    star(x + 37, y + 10, 14)
    star(x + 1, y + 18, 6)
    snooze(x + 9, y + 7)

    paint(x + 3, y + 20, RADIO)
    back = BACK[:6] + BACK[5:] if tick % 20 < 9 else BACK
    paint(x + 16, y + 22 - len(back), back)
    paint(x + 4, y + 7, face)
    paint(x + 4, y + 18, PAW)
    paint(x + 16, y + 18, PAW)
    swing = (0, 1, 1, 0, -1, -1, 0, 0)[(tick // 3) % 8]
    for row, line in enumerate(TAIL):
        offset = round(swing * (row / (len(TAIL) - 1)) ** 2)
        paint(x + 32 + offset, y + 14 + row, (line,))
    return pixels


class Tabby:
    def __init__(self):
        self.pairs = {}
        self.previous = None
        self.animate = os.getenv("SONORA_REDUCED_MOTION") != "1"

    def style(self, front, back):
        slot = 0 if curses.COLORS >= 256 else 1
        pair = (INK[front][slot], INK[back][slot] if back != " " else -1)
        if pair not in self.pairs:
            index = len(self.pairs) + 5  # 1–4 belong to the player controls.
            if index >= curses.COLOR_PAIRS:
                return 0
            curses.init_pair(index, *pair)
            self.pairs[pair] = curses.color_pair(index)
        return self.pairs[pair]

    def draw(self, screen, top, left, width, rows, status=None, *, rainy=False, incremental=False, tick=None):
        if rows < 5 or not curses.has_colors() or curses.COLORS < 8:
            face = (r" /\_/\  z", "( -.- )", " (u u)")
            if rainy:
                face = (r" /\_/\  *", "( T.T )", " (u u)")
            elif status == "Playing":
                face = (r" /\_/\  ♪", "( ^o^ )", " (u u)")
            for i, line in enumerate(face):
                screen.addstr(top + (rows - 3) // 2 + i, left + (width - 9) // 2, line)
            return
        if not self.animate:
            tick = 0
        elif tick is None:
            tick = int(time.monotonic() * 5)
        pixels = scene(width, rows, tick, status, rainy=rainy)
        self.draw_pixels(screen, top, left, pixels, self.previous if incremental else None)
        self.previous = pixels if status is None else None

    def draw_pixels(self, screen, top, left, pixels, previous=None):
        for row in range(len(pixels) // 2):
            y = 2 * row
            if previous and pixels[y] == previous[y] and pixels[y+1] == previous[y+1]:
                continue
            for col, (upper, lower) in enumerate(zip(pixels[y], pixels[y+1])):
                if previous and upper == previous[y][col] and lower == previous[y+1][col]:
                    continue
                if upper == lower == " ":
                    if previous:
                        screen.addch(top + row, left + col, " ", 0)
                    continue
                if upper == lower:
                    char, style = "█", self.style(upper, " ")
                elif upper == " ":
                    char, style = "▄", self.style(lower, " ")
                else:
                    char, style = "▀", self.style(upper, lower)
                screen.addch(top + row, left + col, char, style)
