"""A tiny calico for the Pinfetch header. Two by four pixels per cell."""

import base64
import random
import re
import secrets
import zlib


WIDTH, HEIGHT = 14, 4
COLORS = {
    " ": "00000000", "#": "30263dff", "k": "645771ff", "d": "4b4058ff",
    "w": "fff8ecff", "s": "e7d9ddff", "a": "ea905cff", "g": "ffbd78ff",
    "p": "f1989eff",
}

# The left ear is ginger, the right one has a charcoal cap.
HEAD = (
    "  ##       ##",
    " #gg#     #kk#",
    " #gag#####kdk#",
    " #gppgwwkkppk#",
    " #gggawwwkkkd#",
    "#ggawwwwwwkkks#",
    "#wwwwwwwwwwwww#",
    "#ww##wwwww##ww#",
    "#wppwww#wwwppw#",
    " #swwwwpwwwws#",
    "  #sswwwwwss#",
    "   #########",
)
OPEN = ("#ww#wwwwwww#ww#", "#ww#wwwwwww#ww#")
BACK = (
    "   #######",
    " ##wggggwkk#",
    "#wwgaagwwwkk#",
    "#wwwgawwwwkkd#",
    "#wwwwwwwwwwkd#",
    "#wwwwwwwwwwww#",
    "#swwwwwwwwwws#",
    "#ssssssssssss#",
    " ############",
)
TAIL = (
    " ###",
    "#kkk#",
    "#dddk#",
    " ##ww#",
    " #gg#",
    " #ag#",
    "#ww#",
    "#ww#",
    "###",
)
FEET = (
    ("  #wwwssswwwwwwwssw#", " #www#sss######ssww#", "#www# #ss#    #ss#ww#", " ###   ##      ## ##"),
    ("  #wwwssswwwwwwwssw#", "  #wwss#######ssww#", "  #ww#s#     #ssww#", "   ## #       ####"),
    ("  #wwwwwwwwwwwwwws#", "  #sswww######wwwss#", " #ss##www#  #www##ss#", "  ##  ###    ###  ##"),
    ("  #wwwwwwwwwwwwwws#", "  #ssww#######wwss#", "  #s#ww#      #wws#", "   # ##        ###"),
)


def _pose(frame):
    canvas = [[" "] * (WIDTH * 2) for _ in range(HEIGHT * 4)]

    def put(x, y, rows):
        for j, row in enumerate(rows, y):
            for i, ink in enumerate(row, x):
                if ink != " ":
                    canvas[j][i] = ink

    if frame < 4:
        put(11, 7 - (frame == 1), BACK)
        put(0, 4, HEAD)
        if frame == 3:
            put(0, 10, ("#wwwwwwwwww#ww#", "#ww##wwwwww#ww#"))
        put(2, 14, ("#www#sss#www#", " ###     ###"))
        put(14, 11, ("        ###", "  ######ggg#", " #kkkdwwaaa#", " #dddsssa##", "  #######"))
        if frame == 2:
            put(14, 10, ("  ###", " #kkk#", " #ddd#"))
    else:
        step = frame % 4
        bob = step % 2
        put(21 + bob, 0, TAIL)
        put(10, 4 + bob, BACK)
        put(4, 12, FEET[step])
        put(0, bob, HEAD)
        put(0, 6 + bob, OPEN)
        if not bob:
            put(6, 11, ("#sssss",))
        if frame >= 8:
            canvas = [row[::-1] for row in canvas]
    return ["".join(row) for row in canvas]


# Kitty graphics protocol row/column diacritics for one 14 × 4 pose.
MARKS = "\u0305\u030d\u030e\u0310\u0312\u033d\u033e\u033f\u0346\u034a\u034b\u034c\u0350\u0351"


def _sprite(pose, image_id):
    """Scale each pose independently so Ghostty can't sample a neighbouring frame."""
    palette = {key: bytes.fromhex(value) * 6 for key, value in COLORS.items()}
    pixels = b"".join(b"".join(palette[c] for c in row) * 6 for row in pose)
    data = base64.b64encode(zlib.compress(pixels, 6)).decode("ascii").rstrip("=")
    header = f"a=T,q=2,f=32,o=z,C=1,U=1,s={WIDTH * 12},v={HEIGHT * 24},c={WIDTH},r={HEIGHT},i={image_id}"
    return f"\x1bPtmux;\x1b\x1b_G{header};{data}\x1b\x1b\\\x1b\\"


def _tiles(pose):
    """Leave cells outside the silhouette untouched, including floating tails."""
    for y in range(HEIGHT):
        strip = pose[y * 4:y * 4 + 4]
        for x in range(WIDTH):
            if any(line[x * 2:x * 2 + 2].strip() for line in strip):
                yield (x, y, "\U0010eeee" + MARKS[y] + MARKS[x])


class Calico:
    def __init__(self, exclude=None):
        self.bounds = None
        self.pending = b""
        poses = [_pose(n) for n in range(12)]
        first = 1 + secrets.randbelow(0x1000000 - len(poses))
        if exclude is not None and first <= exclude < first + len(poses):
            first = 1 if exclude > len(poses) else len(poses) + 1
        self.image_ids = range(first, first + len(poses))
        self.upload = "".join(_sprite(pose, i) for pose, i in zip(poses, self.image_ids))
        self.tiles = [tuple(_tiles(pose)) for pose in poses]

    def paint(self, x, y, frame):
        rgb = self.image_ids[frame].to_bytes(3, "big")
        result = ["\x1b[38;2;%d;%d;%dm" % tuple(rgb)]
        last = None
        for dx, dy, tile in self.tiles[frame]:
            if last != (dx, dy):
                result.append(f"\x1b[{y + dy + 1};{x + dx + 1}H")
            result.append(tile)
            last = dx + 1, dy
        return "".join(result) + "\x1b[0m"

    def fit(self, left, right, text, now):
        bounds = left, right - WIDTH, len(text) - HEIGHT
        if self.bounds != bounds:
            self.bounds = bounds
            self.left, self.right, self.floor = bounds
            self.sleep(self.right, now, first=True)
        # The regular layout has only a decorative rule in these corners.
        # The calendar and compact clock need the space between walks.
        self.beds = set()
        for edge in (self.left, self.right):
            offset = edge - left
            if all(not line[offset:offset + WIDTH].strip(" ─") for line in text[-3:]):
                self.beds.add(edge)

    def sleep(self, x, now, first=False):
        self.state = "nap"
        self.x, self.y = x, self.floor
        self.start = now
        self.until = now + (3.5 if first else random.uniform(24, 52))

    def move(self, target, now, aside=False):
        self.state = "aside" if aside else "walk"
        self.start = now
        self.origin = self.x, self.y
        self.target = target
        self.duration = abs(target - self.x) * random.uniform(0.085, 0.12)
        self.until = now + self.duration

    def frame(self, now):
        if now >= self.until:
            if self.state == "nap":
                if self.x == self.right:
                    turn = random.randint(self.left, (self.left + self.right) // 2)
                    self.move(turn, now)
                else:
                    self.move(self.right, now)
                distance = abs(self.target - self.x)
                self.lift = min(self.floor, distance // 4, random.choice((0, 0, 1, 2, 4, 6)))
            elif self.state == "pause":
                self.move(self.right, now)
            elif self.state == "walk" and self.target != self.right:
                self.x, self.y = self.target, self.floor - self.lift
                self.state = "pause"
                self.until = now + random.uniform(1.2, 2.8)
            else:
                self.sleep(self.target, now)

        if self.state == "nap":
            if self.x not in self.beds:
                return None
            # A little breathing, a tail flick, then one suspicious eye.
            cycle = (now - self.start) % 12
            if self.until - now < 0.65 or 8 < cycle < 8.6:
                pose = 3
            elif 4.2 < cycle < 4.6:
                pose = 2
            else:
                pose = int(cycle % 3 > 1.7)
        elif self.state == "pause":
            pose = 5
        else:
            x, y = self.origin
            t = (now - self.start) / self.duration
            self.x = round(x + (self.target - x) * t)
            steps = abs(self.x - x)
            if self.state == "aside":
                # A small hop over the first eight steps, then walk to the edge.
                hop = 1 if 2 <= steps <= 6 else 0
                self.y = max(0, min(self.floor, y + steps // 4) - hop)
            else:
                # Ease out of either bed, including a nap on the left after a click.
                rise = min(self.lift, (self.right - self.x) // 4, self.floor - y + steps // 4)
                self.y = self.floor - rise
            pose = (4 if self.target < x else 8) + steps % 4
        return self.x, self.y, pose

    def delay(self, now):
        interval = 0.06 if self.state in ("walk", "aside") else 0.25
        return min(interval, max(0, self.until - now))

    def mouse(self, data, shown, now):
        """tmux reports one-based SGR coordinates relative to this pane."""
        if not shown:
            self.pending = b""
            return
        self.pending += data
        x, y, frame = shown
        for event in re.finditer(rb"\x1b\[<0;(\d{1,5});(\d{1,5})M", self.pending):
            col, row = (int(value) - 1 for value in event.groups())
            if any(row == y + dy and abs(col - x - dx) <= 1 for dx, dy, _ in self.tiles[frame]):
                dest = self.right if self.right - x >= WIDTH or col < self.left + WIDTH else self.left
                self.move(dest, now, aside=True)
        # Retain only an unfinished report when a read splits a mouse event.
        start = self.pending.rfind(b"\x1b", -20)
        self.pending = self.pending[start:] if start >= 0 and not self.pending.endswith((b"M", b"m")) else b""
