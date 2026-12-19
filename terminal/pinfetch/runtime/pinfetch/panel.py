"""The panel: draws the image and the content, and keeps them up to date.

`run()` is the program that lives in the top pane.
`preview()` prints the same thing once in a normal terminal.
"""

import importlib.util
import os
import secrets
import select
import signal
import sys
import termios
import time
from contextlib import nullcontext
from pathlib import Path

from pinfetch import calico, children, config, ghostty, image, kitty, layout, paths

LEFT = 2      # empty columns before the image
GAP = 3       # empty columns between the image and the content
IMAGE_ONLY_ROWS = 12   # image height when there is no text and image_size is auto


def _image_path(cfg):
    value = cfg.get("image", "").strip()
    if not value or value.lower() == "none":
        return None
    path = Path(os.path.expanduser(value))
    return path if path.is_file() else None


def _plan(cfg, lines, columns, rows, show_image=True, tmux=False):
    """Decide where the image and the text go.

    Returns (image, image_x, text_x, height). image is (path, cols, rows) or None.
    """
    height = len(lines)
    img = _image_path(cfg) if show_image else None
    if not img or not image.kitten_cmd():
        return None, 0, LEFT, max(1, height)

    size = cfg.get("image_size", "auto").strip().lower()
    img_cols = img_rows = 0
    if "x" in size:
        try:
            img_cols, img_rows = (int(v) for v in size.split("x"))
        except ValueError:
            pass
    if img_cols <= 0 or img_rows <= 0:
        img_rows = height or IMAGE_ONLY_ROWS
        cell_w, cell_h = image.cell_pixels(columns, rows, tmux=tmux)
        img_cols = image.box_for(img, img_rows, cell_w, cell_h)
    if img_cols <= 0 or img_rows <= 0:
        return None, 0, LEFT, max(1, height)

    position = cfg.get("image_position", "left").strip().lower()

    if not lines:                           # only the image
        img_cols = min(img_cols, columns - 2 * LEFT)
        if img_cols < 1:
            return None, 0, LEFT, 1
        if position == "center":
            img_x = max(0, (columns - img_cols) // 2)
        elif position == "right":
            img_x = max(0, columns - img_cols - LEFT)
        else:
            img_x = LEFT
        return (img, img_cols, img_rows), img_x, LEFT, img_rows

    content_w = max(layout.width(l) for l in lines)
    if LEFT + img_cols + GAP + content_w > columns:
        return None, 0, LEFT, height        # too narrow: hide the image
    if position == "right":
        img_x, text_x = LEFT + content_w + GAP, LEFT
    else:
        img_x, text_x = LEFT, LEFT + img_cols + GAP
    return (img, img_cols, img_rows), img_x, text_x, max(height, img_rows)


def _write(text):
    data = text.encode("utf-8", "replace")
    while data:
        data = data[os.write(1, data):]


def _log(message):
    """Write a line to the file in $PINFETCH_LOG, if set. Handy when reporting bugs."""
    target = os.environ.get("PINFETCH_LOG")
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + message + "\n")


def _text_rows(lines, x, end=None, *, overwrite=False):
    out = []
    for i, line in enumerate(lines):
        clear = "\x1b[K"
        if end is not None:
            remaining = end - x - layout.width(line)
            # tmux 3.6 discards extended cell offsets on partial EL/ECH. Literal
            # spaces overwrite in place so the next Unicode pose reuses them.
            if overwrite:
                clear = " " * max(0, remaining)
            else:
                clear = f"\x1b[{remaining}X" if remaining > 0 else ""
        out.append(f"\x1b[{i + 1};{x + 1}H{line}{layout.RESET}{clear}")
    return out


class Panel:
    def __init__(self):
        self.cfg = config.load()
        self.redraw_all = True
        self.refresh_requested = False
        self.last_plan = None
        self.last_image_mtime = None
        self.stop = False
        self.pid_files = []
        self.in_ghostty = ghostty.in_session()
        self.image_id = None
        self.image_visible = False
        self.last_size = None
        self.cat = None
        self.shown = None
        self.text = []

    # --- window size -------------------------------------------------------

    def fit_height(self, rows_needed):
        """Fit the pane to the panel content."""
        if self.in_ghostty:
            return ghostty.fit_height(rows_needed)
        for _ in range(5):
            size = os.get_terminal_size()
            if size.lines == rows_needed:
                return size
            result = kitty.rc("resize-window", "--self", "--axis", "vertical",
                              "--increment", str(rows_needed - size.lines))
            if not result or result.returncode != 0:
                break
            time.sleep(0.08)
        return os.get_terminal_size()

    # --- process id files, so `fv` can close the panel without remote control ---

    def write_pid_files(self, data):
        me = kitty.window_id()
        tab = kitty.tab_of(data, me)
        if not tab:
            return
        for win in kitty.others_in(tab, me):
            f = paths.runtime_dir() / f"header-for-{win['id']}"
            f.write_text(str(os.getpid()))
            self.pid_files.append(f)
        _log(f"pid files: {[f.name for f in self.pid_files]}")

    def remove_pid_files(self):
        for f in self.pid_files:
            try:
                f.unlink()
            except OSError:
                pass

    # --- drawing -------------------------------------------------------------

    def content(self):
        # Keep the installed Rosé formatter in this process between refreshes.
        # Other commands retain the normal command layout and timeout.
        if self.cfg.get("content") == "cmd:python3 ~/.config/pinfetch/rose.py":
            script = Path.home() / ".config/pinfetch/rose.py"
            theme = paths.CONFIG_DIR.parent / "ghostty/auto/theme.ghostty"
            try:
                stamp = (script.stat().st_ctime_ns, theme.stat().st_ctime_ns if theme.exists() else None)
                if getattr(self, "rose_stamp", None) != stamp:
                    spec = importlib.util.spec_from_file_location("pinfetch_rose", script)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    if str(script.parent) not in sys.path:
                        sys.path.append(str(script.parent))  # optional contributions view
                    self.rose = module
                    self.rose_stamp = stamp
                rows = self.rose.lines(self.cfg)
                while rows and not layout.ANSI.sub("", rows[-1]).strip():
                    rows.pop()
                return rows
            except (OSError, ValueError, ImportError, AttributeError, SyntaxError, KeyError, TypeError):
                pass
        return layout.render(self.cfg)

    def draw(self):
        lines = self.content()
        size = os.get_terminal_size()
        show_image = not self.in_ghostty or self.image_id is not None
        img, img_x, x, height = _plan(self.cfg, lines, *size, show_image=show_image, tmux=self.in_ghostty)
        mtime = None
        if img:
            try:
                mtime = img[0].stat().st_mtime_ns
            except OSError:
                pass  # The configured file may be replaced while drawing.
        if (img, img_x, x, height) != self.last_plan or mtime != self.last_image_mtime:
            self.redraw_all = True

        refit = False
        if self.redraw_all:
            fitted = self.fit_height(height)
            if fitted != size:
                size = fitted
                img, img_x, x, fitted_height = _plan(
                    self.cfg, lines, *size, show_image=show_image, tmux=self.in_ghostty,
                )
                refit = height != fitted_height
                height = fitted_height
            self.last_plan = (img, img_x, x, height)
            self.last_image_mtime = mtime
            if not self.in_ghostty or self.image_visible:
                image.clear(self.image_id)
                self.image_visible = False
            _write("\x1b[2J")
        if self.in_ghostty:
            lines = lines[:size.lines]
            lines += [""] * (size.lines - len(lines))
        # tmux images use cells as placeholders. Preserve them to the right of the boxes.
        text_end = img_x if self.in_ghostty and img and x < img_x else None
        right = (text_end or size.columns) - 1
        if (self.in_ghostty and self.image_id and config.is_yes(self.cfg.get("cat"))
                and any(lines) and right - x >= 2 * calico.WIDTH and size.lines >= calico.HEIGHT):
            if not self.cat:
                self.cat = calico.Calico(exclude=self.image_id)
                _write(self.cat.upload + "\x1b[?1000h\x1b[?1006h")
                self.cat.upload = ""
            plain = [layout.ANSI.sub("", line) for line in lines]
            self.cat.fit(x, right, plain, time.monotonic())
        elif self.cat:
            self.remove_cat()

        # Cache the original ANSI rows, including the empty row below the quote.
        # Movement must never rerun fastfetch or overwrite the GIF placeholders.
        previous = self.text
        end = (text_end or size.columns) if self.in_ghostty else text_end
        self.text = _text_rows(lines, x, end=end, overwrite=self.in_ghostty)
        self.animate(time.monotonic(), full=True, previous=None if self.redraw_all else previous)
        if self.redraw_all and img:
            path, cols, rows = img
            self.image_visible = image.place(path, cols, rows, img_x, 0, image_id=self.image_id)
        self.redraw_all = refit
        self.last_size = size
        self.height = height
        _log(f"draw: window {size.lines}x{size.columns}, panel height {height}, "
             f"image {f'{img[1]}x{img[2]} at column {img_x}' if img else 'no'}, "
             f"content starts at column {x}")

    def animate(self, now, full=False, previous=None):
        frame = self.cat.frame(now) if self.cat else None
        if not full and self.shown == frame:
            return
        rows = self.text
        if full and previous and len(previous) == len(rows) and self.in_ghostty:
            changed = {i for i, row in enumerate(rows) if previous[i] != row}
            if self.shown:
                y = self.shown[1]
                covered = range(y, y + calico.HEIGHT)
                if frame != self.shown or changed.intersection(covered):
                    changed.update(covered)
            if not changed and frame == self.shown:
                return
            rows = [row for i, row in enumerate(rows) if i in changed]
        elif not full and self.shown:
            y = self.shown[1]
            rows = rows[y:y + calico.HEIGHT]
        overlay = self.cat.paint(*frame) if frame else ""
        _write("".join(rows) + overlay)
        self.shown = frame

    def remove_cat(self):
        _write("\x1b[?1006l\x1b[?1000l")
        for image_id in self.cat.image_ids:
            image.clear(image_id)
        self.cat = None
        self.shown = None
        self.text = []

    # --- main loop -----------------------------------------------------------

    def run(self):
        # In Ghostty a same-size WINCH also requests a text-only refresh.
        # Keep it pending if the signal arrives while the previous draw runs.
        flag = "refresh_requested" if self.in_ghostty else "redraw_all"
        signal.signal(signal.SIGWINCH, lambda *_: setattr(self, flag, True))
        def stop(*_):
            self.stop = True
            children.cancel()

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGHUP, stop)

        old = _quiet_terminal()
        try:
            if self.in_ghostty:
                if ghostty.enable_images():
                    self.image_id = 1 + secrets.randbelow(2**24 - 1)
            else:
                self.write_pid_files(kitty.ls())
            last_draw = 0.0
            last_check = time.monotonic()
            next_config = 0.0
            config_stamp = None
            while not self.stop:
                now = time.monotonic()
                if now >= next_config:
                    try:
                        info = paths.CONFIG_FILE.stat()
                        stamp = (info.st_ino, info.st_ctime_ns, info.st_size)
                    except OSError:
                        stamp = ()
                    if stamp != config_stamp:
                        config_stamp = stamp
                        cfg = config.load()
                        if cfg != self.cfg:
                            self.cfg = cfg
                            self.refresh_requested = True
                    next_config = now + 0.25
                refresh = config.as_int(self.cfg, "refresh", 60)
                if self.in_ghostty and os.get_terminal_size() != self.last_size:
                    self.redraw_all = True
                if self.redraw_all or self.refresh_requested or (refresh > 0 and now - last_draw >= refresh):
                    self.refresh_requested = False
                    self.draw()
                    last_draw = now
                elif self.cat:
                    self.animate(now)
                if now - last_check >= 3:
                    last_check = now
                    if self._alone():
                        break
                if self.cat:
                    delay = self.cat.delay(time.monotonic())
                    if select.select([sys.stdin], [], [], delay)[0]:
                        data = os.read(sys.stdin.fileno(), 1024)
                        if not data:
                            break
                        self.cat.mouse(data, self.shown, time.monotonic())
                else:
                    if select.select([sys.stdin], [], [], .25)[0] and not os.read(0, 1024):
                        break
        finally:
            self.remove_pid_files()
            try:
                if self.cat:
                    self.remove_cat()
                if self.in_ghostty and self.image_visible:
                    image.clear(self.image_id)
            except OSError:
                pass  # The pane may already have been closed.
            _restore_terminal(old)

    def _alone(self):
        """Close the panel when no other window is left in this tab."""
        if self.in_ghostty:
            return ghostty.alone()
        data = kitty.ls()
        if data is None:
            return False
        tab = kitty.tab_of(data, kitty.window_id())
        return tab is not None and not kitty.others_in(tab, kitty.window_id())


def _quiet_terminal():
    """Hide the cursor, stop key echo and line wrap. Returns the old settings."""
    _write("\x1b[?25l\x1b[?7l")
    try:
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        new = termios.tcgetattr(fd)
        new[3] &= ~(termios.ECHO | termios.ICANON)
        termios.tcsetattr(fd, termios.TCSANOW, new)
        return old
    except (termios.error, ValueError, OSError):
        return None


def _restore_terminal(old):
    try:
        _write("\x1b[?25h\x1b[?7h")
    except OSError:
        pass
    if old is not None:
        try:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSANOW, old)
        except (termios.error, OSError):
            pass


def run():
    try:
        Panel().run()
    except OSError:
        if sys.stdout.isatty():
            raise
    return 0


def preview():
    """Print the panel once at the cursor, in any terminal."""
    cfg = config.load()
    lines = layout.render(cfg)
    try:
        size = os.get_terminal_size()
        columns, rows = size.columns, size.lines
    except OSError:
        columns, rows = 200, 50
    in_ghostty = ghostty.in_session()
    if sys.stdout.isatty():
        img, img_x, x, height = _plan(cfg, lines, columns, rows, tmux=in_ghostty)
    else:
        img, img_x, x, height = None, 0, LEFT, len(lines)

    with ghostty.preview_images() if in_ghostty and img else nullcontext(True) as enabled:
        if img and enabled:
            path, cols, img_rows = img
            room = min(height, max(0, rows - 1))
            if room:
                _write("\n" * room + f"\x1b[{room}A")
                image_id = 1 + secrets.randbelow(2**32 - 1) if in_ghostty else None
                image.place(path, cols, min(img_rows, room), img_x, _cursor_row(), image_id=image_id)
        elif img:
            x, height = LEFT, len(lines)
    for line in lines:
        _write(" " * x + line + layout.RESET + "\n")
    for _ in range(height - len(lines)):
        _write("\n")
    return 0


def _cursor_row():
    """Current cursor row (0-based), asked from the terminal."""
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        new = termios.tcgetattr(fd)
        new[3] &= ~(termios.ECHO | termios.ICANON)
        termios.tcsetattr(fd, termios.TCSANOW, new)
        _write("\x1b[6n")
        reply = b""
        deadline = time.monotonic() + 1
        while not reply.endswith(b"R"):
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([fd], [], [], left)[0]:
                return 0
            reply += os.read(fd, 1)
        return int(reply.split(b"[")[1].split(b";")[0]) - 1
    except (ValueError, IndexError, OSError):
        return 0
    finally:
        termios.tcsetattr(fd, termios.TCSANOW, old)
