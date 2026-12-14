"""Small moving sprites for the harbour, drawn in the same two-pixel cells."""

_INK = 0x111329
_WIRE = 0x302645


def _stamp(grid, x, y, rows, colors, flip=False, behind=False):
    for j, row in enumerate(rows, y):
        if not 0 <= j < len(grid):
            continue
        line = grid[j]
        for i, token in enumerate(row[::-1] if flip else row, x):
            if token == '.' or not 0 <= i < len(line):
                continue
            if behind and line[i] in (_INK, _WIRE):
                continue
            line[i] = colors[token]


def boat(grid, seconds, day, minute, shore, rail, *, demo=False):
    """Depart before sunrise and return at dusk, behind the bridge wires."""
    outbound = 240 <= minute < 420
    returning = 960 <= minute < 1140
    if not (outbound or returning) or rail - shore < 6:
        return

    width = len(grid[0])
    phase = int(seconds * 2)
    colors = {'#': _INK, 'r': 0xC95856, 'w': 0xFAC495, 's': 0x83BCBF,
              'l': 0xFFFFBC if phase % 4 else 0xFFDA83,
              '~': 0x8BA1C8 if day < .45 else 0xADF0E8, 'g': 0xEB9877}
    # Bow points right. The two bottom rows are wake and lantern reflections.
    rows = (
        '..........#.........',
        '........###.........',
        '........w.#.wwww....',
        '........l.#.s#l#..##',
        '.....###########rrr.',
        '......#rrrrrrrrrr#..',
        ('..~~...##########.~.', '~~..~~.##########...')[phase % 2],
        ('....~...g...~.gg....', '.~~....~.g...gg.....')[phase // 2 % 2],
    )
    span = width + len(rows[0])
    if demo and (outbound or returning):
        progress = (minute - (960 if returning else 240)) / 180
    else:
        progress = (seconds * 2 / span + .33) % 1
    x = round(progress * span) - len(rows[0])
    if returning:
        x = width - x - len(rows[0])
    y = rail - len(rows) - int(rail - shore >= 9 and phase % 8 < 3)
    _stamp(grid, x, y, rows, colors, flip=returning, behind=True)


_SITTING = (
    '.o...o......',
    '.owwwo......',
    '#oowww#.....',
    '#w#w#w#.....',
    '#wwpww##....',
    '.#rrr#oo#...',
    '.#www#wo#...',
    '.#wsw#so#oo#',
    '.#w#w#ssso#.',
)
_WALKING = (
    '.o...o....o#',
    '.owwwo...#o#',
    '#oowww###o#.',
    '#w#w#w#woo#.',
    '#wwpwwwwwo#.',
    '.#rrrwwsss#.',
    '..#w###s##..',
)
_ASLEEP = (
    '.o...o......',
    '.owwwo####..',
    '#oowww#ooo#.',
    '#swsws#wsoo#',
    '#wwpwwsswwo#',
)


def rooftop(grid, seconds, day, *, demo=False, rainy=False):
    """A little calico patrols a ledge, sits, then curls up for a nap."""
    h, w = len(grid), len(grid[0])
    if h < 32 or w < 44:
        return
    ledge = min(33, max(17, w // 4))
    roof = h - min(5, max(2, h // 18))
    rim = 0x8AA8C1 if rainy else (0xF5B494 if day > .35 else 0xAD83A2)
    for y in range(roof, h):
        grid[y][-ledge:] = [rim if y == roof else _INK] * ledge
    grid[roof + 1][-ledge + 1:] = [0x413551] * (ledge - 1)

    colors = {'#': 0x151229, 'w': 0xFFF0CE if day > .35 else 0xE1CEE0,
              's': 0xA98C9E, 'o': 0xF39A60, 'p': 0xC65366, 'r': 0xE64361}
    t = seconds if demo else seconds % 48
    travel = ledge - len(_SITTING[0]) - 4
    step = int(seconds * 4)
    left = w - ledge + 2
    turn = 15 if demo else 13
    flip = False
    if rainy or h < 40 or t >= 18:
        rows = _ASLEEP
        x = left if demo and rainy and h >= 40 else left + travel
        if step % 14 < 6:
            rows = ('.o...o.###..', '.owwwo#ooo#.') + rows[2:]
    elif 5 <= t < turn:
        rows = _SITTING
        x = left
        if step % 10 < 5:
            rows = rows[:6] + ('.#www#wo#.o#', '.#wsw#so#o#.') + rows[8:]
        if step % 19 == 10:
            rows = rows[:3] + ('#swsws#.....',) + rows[4:]
    else:
        rows = _WALKING
        flip = t >= turn
        x = left + round(travel * ((t-turn)/(18-turn) if flip else (5-t)/5))
        if step % 2:
            rows = rows[:-1] + ('.#w####ss#..',)
    _stamp(grid, x, roof - len(rows), rows, colors, flip=flip)
