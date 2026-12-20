"""Opt-in, bounded listening totals. No track identity is stored on disk."""
from contextlib import closing
from datetime import date, timedelta
import os
from pathlib import Path
import sqlite3


def stats_path():
    root = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    return root / "alpaca-sonora/listening.sqlite3"


def record(day, source, seconds, tracks):
    path = stats_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    os.close(fd)
    with closing(sqlite3.connect(path, timeout=.1)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS listening (
                      day TEXT, source TEXT, seconds INTEGER, starts INTEGER,
                      PRIMARY KEY (day, source)) WITHOUT ROWID""")
        db.execute("""INSERT INTO listening VALUES (?, ?, ?, ?)
                      ON CONFLICT(day, source) DO UPDATE SET
                      seconds=seconds+excluded.seconds, starts=starts+excluded.starts""",
                   (day.isoformat(), source, seconds, tracks))
        db.execute("DELETE FROM listening WHERE day < ?", ((day - timedelta(days=365)).isoformat(),))


def totals():
    path = stats_path()
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=.1)) as db:
        rows = db.execute("SELECT day, source, seconds, starts FROM listening ORDER BY day DESC, source")
        return [dict(day=day, source=source, seconds=seconds, starts=starts)
                for day, source, seconds, starts in rows]


class Listening:
    def __init__(self):
        self.track = self.segment = None

    def update(self, source, track, playing, now):
        key = (source, track) if track else None
        earlier = self.segment
        if earlier and playing and earlier[0] == key:
            return
        self.flush(now)
        if playing and key:
            # Count an observed track start once across pause/resume transitions.
            self.segment = key, date.today(), now, int(self.track != key)
            self.track = key
        elif key != self.track:
            self.track = None

    def flush(self, now):
        if self.segment:
            (source, _), day, started, tracks = self.segment
            self.segment = None
            record(day, source, max(0, round(now - started)), tracks)
