"""SQLite storage for events and their delivery state."""
import contextlib, hashlib, json, os, sqlite3, time

STATES = ("pending", "sending", "delivered", "failed")

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id           INTEGER PRIMARY KEY,
    key          TEXT NOT NULL UNIQUE,
    target       TEXT NOT NULL,
    payload      TEXT NOT NULL,
    state        TEXT NOT NULL DEFAULT 'pending',
    attempts     INTEGER NOT NULL DEFAULT 0,
    next_attempt REAL NOT NULL,
    claimed_by   TEXT,
    claimed_at   REAL,
    created_at   REAL NOT NULL
)
"""


class InvalidEvent(ValueError):
    pass


def parse_event(text):
    """Decode one event, or raise InvalidEvent with a message for the sender."""
    try:
        event = json.loads(text)
    except ValueError:
        raise InvalidEvent("event is not valid JSON")
    if not isinstance(event, dict) or "payload" not in event:
        raise InvalidEvent("event needs a target and a payload")
    if not str(event.get("target", "")).startswith(("http://", "https://")):
        raise InvalidEvent("target must be an http or https URL")
    return event


def event_key(event):
    """Identify an event by its content."""
    content = json.dumps([event["target"], event["payload"]], sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()


class Store:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self.path = os.path.join(data_dir, "courier.db")
        with self._connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.execute(SCHEMA)

    @contextlib.contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            yield db
        finally:
            db.close()

    @contextlib.contextmanager
    def _write(self):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.execute("COMMIT")

    def add(self, event, key):
        """Store an event. Returns (id, created); a known key is not stored again."""
        now = time.time()
        with self._write() as db:
            known = db.execute("SELECT id FROM events WHERE key = ?", (key,)).fetchone()
            if known:
                return known["id"], False
            cursor = db.execute(
                "INSERT INTO events (key, target, payload, next_attempt, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (key, event["target"], json.dumps(event["payload"]), now, now))
            return cursor.lastrowid, True

    def claim(self, worker_id, limit):
        """Claim up to `limit` due events that share one target."""
        now = time.time()
        with self._write() as db:
            first = db.execute(
                "SELECT target FROM events WHERE state = 'pending' AND next_attempt <= ?"
                " ORDER BY next_attempt, id LIMIT 1", (now,)).fetchone()
            if not first:
                return []
            rows = db.execute(
                "SELECT * FROM events WHERE state = 'pending' AND next_attempt <= ?"
                " AND target = ? ORDER BY next_attempt, id LIMIT ?",
                (now, first["target"], limit)).fetchall()
            db.executemany(
                "UPDATE events SET state = 'sending', attempts = attempts + 1,"
                " claimed_by = ?, claimed_at = ? WHERE id = ?",
                [(worker_id, now, row["id"]) for row in rows])
        return [dict(row, attempts=row["attempts"] + 1) for row in rows]

    def finish(self, worker_id, event_id, state, next_attempt=0):
        """Record the outcome of a claim, unless the claim has since been released."""
        with self._write() as db:
            db.execute(
                "UPDATE events SET state = ?, next_attempt = ?, claimed_by = NULL"
                " WHERE id = ? AND claimed_by = ?",
                (state, next_attempt, event_id, worker_id))

    def release_expired(self, lease):
        """Return claims older than `lease` seconds to the queue."""
        now = time.time()
        with self._write() as db:
            db.execute(
                "UPDATE events SET state = 'pending', next_attempt = ?, claimed_by = NULL"
                " WHERE state = 'sending' AND claimed_at < ?", (now, now - lease))

    def retry(self, event_id):
        """Queue a failed event again. Returns False if it is not a failed event."""
        with self._write() as db:
            cursor = db.execute(
                "UPDATE events SET state = 'pending', attempts = 0, next_attempt = ?"
                " WHERE id = ? AND state = 'failed'", (time.time(), event_id))
            return cursor.rowcount == 1

    def events(self):
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM events ORDER BY id")]

    def counts(self):
        with self._connect() as db:
            found = dict(db.execute("SELECT state, COUNT(*) FROM events GROUP BY state").fetchall())
        return {state: found.get(state, 0) for state in STATES}
