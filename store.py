"""BentoLoop storage — SQLite, zero setup.

Pages (bento link-in-bio pages), tiles (widgets on the grid), version history
(last 20 snapshots per page, for undo), analytics (visits + clicks),
subscribers, contact messages, and global settings.
"""
import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT UNIQUE NOT NULL,
    title TEXT DEFAULT '',
    bio TEXT DEFAULT '',
    avatar_url TEXT DEFAULT '',
    theme TEXT DEFAULT 'midnight',
    published INTEGER DEFAULT 0,
    badge INTEGER DEFAULT 1,
    custom_domain TEXT DEFAULT '',
    pixel_id TEXT DEFAULT '',
    ads_id TEXT DEFAULT '',
    cookie_banner INTEGER DEFAULT 0,
    robots TEXT DEFAULT 'index',
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS tiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL,
    type TEXT NOT NULL,
    size TEXT DEFAULT 'small',
    position INTEGER DEFAULT 0,
    data TEXT DEFAULT '{}',
    clicks INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL,
    snapshot TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS visits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL,
    referrer TEXT DEFAULT '',
    ts INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS clicks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL,
    tile_id INTEGER NOT NULL,
    ts INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS subscribers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL,
    email TEXT NOT NULL,
    ts INTEGER NOT NULL,
    UNIQUE(page_id, email)
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL,
    name TEXT DEFAULT '',
    email TEXT DEFAULT '',
    message TEXT DEFAULT '',
    ts INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT DEFAULT ''
);
"""

MAX_VERSIONS = 20


def now():
    return int(time.time())


class Store:
    def __init__(self, path="bentoloop.db"):
        self.path = str(path)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # -- pages -------------------------------------------------------------
    def create_page(self, slug, title="", bio="", avatar_url="", theme="midnight"):
        ts = now()
        cur = self.conn.execute(
            "INSERT INTO pages (slug, title, bio, avatar_url, theme, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (slug, title, bio, avatar_url, theme, ts, ts),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_page(self, page_id):
        row = self.conn.execute("SELECT * FROM pages WHERE id=?", (page_id,)).fetchone()
        return dict(row) if row else None

    def get_page_by_slug(self, slug):
        row = self.conn.execute("SELECT * FROM pages WHERE slug=?", (slug,)).fetchone()
        return dict(row) if row else None

    def get_page_by_domain(self, host):
        host = host.split(":")[0].lower()
        row = self.conn.execute(
            "SELECT * FROM pages WHERE lower(custom_domain)=?", (host,)
        ).fetchone()
        return dict(row) if row else None

    def list_pages(self):
        rows = self.conn.execute("SELECT * FROM pages ORDER BY updated_at DESC").fetchall()
        return [dict(r) for r in rows]

    def update_page(self, page_id, **fields):
        fields["updated_at"] = now()
        sets = ", ".join(f"{k}=?" for k in fields)
        self.conn.execute(
            f"UPDATE pages SET {sets} WHERE id=?", (*fields.values(), page_id)
        )
        self.conn.commit()

    def delete_page(self, page_id):
        self.conn.execute("DELETE FROM tiles WHERE page_id=?", (page_id,))
        self.conn.execute("DELETE FROM versions WHERE page_id=?", (page_id,))
        self.conn.execute("DELETE FROM visits WHERE page_id=?", (page_id,))
        self.conn.execute("DELETE FROM clicks WHERE page_id=?", (page_id,))
        self.conn.execute("DELETE FROM subscribers WHERE page_id=?", (page_id,))
        self.conn.execute("DELETE FROM messages WHERE page_id=?", (page_id,))
        self.conn.execute("DELETE FROM pages WHERE id=?", (page_id,))
        self.conn.commit()

    # -- tiles -------------------------------------------------------------
    def add_tile(self, page_id, wtype, size="small", data=None):
        pos = self.conn.execute(
            "SELECT COALESCE(MAX(position), -1)+1 AS p FROM tiles WHERE page_id=?",
            (page_id,),
        ).fetchone()["p"]
        cur = self.conn.execute(
            "INSERT INTO tiles (page_id, type, size, position, data) VALUES (?, ?, ?, ?, ?)",
            (page_id, wtype, size, pos, json.dumps(data or {})),
        )
        self.conn.commit()
        self.snapshot(page_id)
        return cur.lastrowid

    def get_tile(self, tile_id):
        row = self.conn.execute("SELECT * FROM tiles WHERE id=?", (tile_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["data"] = json.loads(d["data"] or "{}")
        return d

    def list_tiles(self, page_id):
        rows = self.conn.execute(
            "SELECT * FROM tiles WHERE page_id=? ORDER BY position", (page_id,)
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["data"] = json.loads(d["data"] or "{}")
            out.append(d)
        return out

    def update_tile(self, tile_id, size=None, data=None):
        tile = self.get_tile(tile_id)
        if not tile:
            return False
        if size is not None:
            self.conn.execute("UPDATE tiles SET size=? WHERE id=?", (size, tile_id))
        if data is not None:
            self.conn.execute(
                "UPDATE tiles SET data=? WHERE id=?", (json.dumps(data), tile_id)
            )
        self.conn.commit()
        self.snapshot(tile["page_id"])
        return True

    def delete_tile(self, tile_id):
        tile = self.get_tile(tile_id)
        if not tile:
            return False
        self.conn.execute("DELETE FROM tiles WHERE id=?", (tile_id,))
        self.conn.commit()
        self.snapshot(tile["page_id"])
        return True

    def move_tile(self, tile_id, direction):
        """direction: -1 (earlier) or +1 (later) in grid order."""
        tile = self.get_tile(tile_id)
        if not tile:
            return False
        tiles = self.list_tiles(tile["page_id"])
        idx = next((i for i, t in enumerate(tiles) if t["id"] == tile_id), None)
        if idx is None:
            return False
        j = idx + direction
        if j < 0 or j >= len(tiles):
            return False
        a, b = tiles[idx], tiles[j]
        self.conn.execute("UPDATE tiles SET position=? WHERE id=?", (b["position"], a["id"]))
        self.conn.execute("UPDATE tiles SET position=? WHERE id=?", (a["position"], b["id"]))
        self.conn.commit()
        self.snapshot(tile["page_id"])
        return True

    def reorder_tile(self, tile_id, new_index):
        """Drag-and-drop: move a tile to an absolute position in the grid."""
        tile = self.get_tile(tile_id)
        if not tile:
            return False
        tiles = [t for t in self.list_tiles(tile["page_id"]) if t["id"] != tile_id]
        new_index = max(0, min(new_index, len(tiles)))
        tiles.insert(new_index, tile)
        for i, t in enumerate(tiles):
            self.conn.execute("UPDATE tiles SET position=? WHERE id=?", (i, t["id"]))
        self.conn.commit()
        self.snapshot(tile["page_id"])
        return True

    # -- versions / undo ----------------------------------------------------
    def snapshot(self, page_id):
        page = self.get_page(page_id)
        if not page:
            return
        snap = json.dumps({"page": page, "tiles": self.list_tiles(page_id)})
        self.conn.execute(
            "INSERT INTO versions (page_id, snapshot, created_at) VALUES (?, ?, ?)",
            (page_id, snap, now()),
        )
        # keep only the last MAX_VERSIONS
        self.conn.execute(
            """DELETE FROM versions WHERE page_id=? AND id NOT IN
               (SELECT id FROM versions WHERE page_id=? ORDER BY id DESC LIMIT ?)""",
            (page_id, page_id, MAX_VERSIONS),
        )
        self.conn.commit()

    def version_count(self, page_id):
        return self.conn.execute(
            "SELECT COUNT(*) AS c FROM versions WHERE page_id=?", (page_id,)
        ).fetchone()["c"]

    def undo(self, page_id):
        """Restore the second-newest snapshot (newest is the current state)."""
        rows = self.conn.execute(
            "SELECT * FROM versions WHERE page_id=? ORDER BY id DESC LIMIT 2",
            (page_id,),
        ).fetchall()
        if len(rows) < 2:
            return False
        snap = json.loads(rows[1]["snapshot"])
        page = snap["page"]
        self.conn.execute("DELETE FROM tiles WHERE page_id=?", (page_id,))
        for t in snap["tiles"]:
            self.conn.execute(
                "INSERT INTO tiles (id, page_id, type, size, position, data, clicks)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (t["id"], page_id, t["type"], t["size"], t["position"],
                 json.dumps(t["data"]), t.get("clicks", 0)),
            )
        keep = {k: page[k] for k in
                ("title", "bio", "avatar_url", "theme", "published", "badge",
                 "custom_domain", "pixel_id", "ads_id", "cookie_banner", "robots")
                if k in page}
        if keep:
            self.update_page(page_id, **keep)
        # drop the newest snapshot so a second undo goes one step further back
        self.conn.execute("DELETE FROM versions WHERE id=?", (rows[0]["id"],))
        self.conn.commit()
        return True

    # -- analytics ---------------------------------------------------------
    def record_visit(self, page_id, referrer=""):
        self.conn.execute(
            "INSERT INTO visits (page_id, referrer, ts) VALUES (?, ?, ?)",
            (page_id, referrer, now()),
        )
        self.conn.commit()

    def record_click(self, page_id, tile_id):
        self.conn.execute(
            "INSERT INTO clicks (page_id, tile_id, ts) VALUES (?, ?, ?)",
            (page_id, tile_id, now()),
        )
        self.conn.execute("UPDATE tiles SET clicks=clicks+1 WHERE id=?", (tile_id,))
        self.conn.commit()

    def stats(self, page_id, days=None):
        q = "SELECT COUNT(*) AS c FROM visits WHERE page_id=?"
        args = [page_id]
        if days is not None:
            q += " AND ts>=?"
            args.append(now() - days * 86400)
        visits = self.conn.execute(q, args).fetchone()["c"]
        q2 = "SELECT COUNT(*) AS c FROM clicks WHERE page_id=?"
        args2 = [page_id]
        if days is not None:
            q2 += " AND ts>=?"
            args2.append(now() - days * 86400)
        clicks = self.conn.execute(q2, args2).fetchone()["c"]
        referrers = self.conn.execute(
            """SELECT COALESCE(NULLIF(referrer,''),'(direct)') AS r, COUNT(*) AS c
               FROM visits WHERE page_id=? GROUP BY r ORDER BY c DESC LIMIT 10""",
            (page_id,),
        ).fetchall()
        top_tiles = self.conn.execute(
            """SELECT t.id, t.type, t.clicks FROM tiles t
               WHERE t.page_id=? ORDER BY t.clicks DESC LIMIT 5""",
            (page_id,),
        ).fetchall()
        subs = self.conn.execute(
            "SELECT COUNT(*) AS c FROM subscribers WHERE page_id=?", (page_id,)
        ).fetchone()["c"]
        return {
            "visits": visits,
            "clicks": clicks,
            "subscribers": subs,
            "referrers": [dict(r) for r in referrers],
            "top_tiles": [dict(r) for r in top_tiles],
        }

    # -- subscribers / messages --------------------------------------------
    def subscribe(self, page_id, email):
        email = (email or "").strip().lower()
        if "@" not in email:
            return False
        try:
            self.conn.execute(
                "INSERT INTO subscribers (page_id, email, ts) VALUES (?, ?, ?)",
                (page_id, email, now()),
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def list_subscribers(self, page_id):
        rows = self.conn.execute(
            "SELECT * FROM subscribers WHERE page_id=? ORDER BY ts DESC", (page_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    def add_message(self, page_id, name, email, message):
        self.conn.execute(
            "INSERT INTO messages (page_id, name, email, message, ts) VALUES (?, ?, ?, ?, ?)",
            (page_id, name, email, message, now()),
        )
        self.conn.commit()

    def list_messages(self, page_id):
        rows = self.conn.execute(
            "SELECT * FROM messages WHERE page_id=? ORDER BY ts DESC", (page_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    # -- settings ----------------------------------------------------------
    def get_setting(self, key, default=""):
        row = self.conn.execute(
            "SELECT value FROM settings WHERE key=?", (key,)
        ).fetchone()
        return row["value"] if row else default

    def set_setting(self, key, value):
        self.conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        self.conn.commit()
