"""The most recent opt-in local playback checkpoint."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3


class Session:
    def __init__(self, root):
        data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
        self.path = data / "alpaca-sonora/local-session.sqlite3"
        self.root = str(root)

    def restore(self, library):
        if not self.path.is_file():
            return 0
        try:
            with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True, timeout=.1)) as db:
                row = db.execute("SELECT track, playlist, idx, position FROM session WHERE root=?",
                                 (self.root,)).fetchone()
            if not row:
                return 0
            track, playlist, index, position = row
            if playlist:
                try:
                    library.select(playlist)
                except (OSError, RuntimeError):
                    pass  # The track can still be present after removing its playlist.
            if (type(index) is int and 0 <= index < len(library.queue)
                    and library.queue[index].as_uri() == track):
                library.index = index
            else:
                library.select(track)
            return position if type(position) is int and 0 <= position < 2**63 else 0
        except (OSError, sqlite3.Error, RuntimeError, TypeError):
            library.queue, library.index, library.playlist = library.tracks, 0, None
            return 0

    def save(self, library, position):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        os.close(fd)
        track = library.queue[library.index].as_uri()
        with closing(sqlite3.connect(self.path, timeout=.1)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS session (
                          id INTEGER PRIMARY KEY CHECK(id=1), root TEXT, track TEXT,
                          playlist TEXT, idx INTEGER, position INTEGER)""")
            db.execute("INSERT OR REPLACE INTO session VALUES (1, ?, ?, ?, ?, ?)",
                       (self.root, track, library.playlist, library.index, position))
