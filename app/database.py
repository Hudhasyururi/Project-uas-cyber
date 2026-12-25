"""Database adapter: PostgreSQL in production, SQLite for isolated tests."""
import os, re, sqlite3
from pathlib import Path

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, event_type TEXT NOT NULL, source_ip TEXT, username TEXT, message TEXT);
CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, source_ip TEXT, type TEXT NOT NULL, severity TEXT NOT NULL, message TEXT NOT NULL, action TEXT, acknowledged INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS blocked_ips(id INTEGER PRIMARY KEY, ip TEXT UNIQUE NOT NULL, detection_type TEXT, failed_attempts INTEGER DEFAULT 0, reason TEXT, blocked_at TEXT NOT NULL, source TEXT NOT NULL, active INTEGER DEFAULT 1, blocked_until TEXT);
CREATE TABLE IF NOT EXISTS attack_attempts(id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, source_ip TEXT NOT NULL, username TEXT, outcome TEXT NOT NULL, event_id INTEGER);
CREATE TABLE IF NOT EXISTS system_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS client_ip_lockouts(ip TEXT PRIMARY KEY, strike_count INTEGER NOT NULL DEFAULT 0, blocked_until TEXT, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS block_history(id INTEGER PRIMARY KEY, ip TEXT NOT NULL, action TEXT NOT NULL, reason TEXT, source TEXT, timestamp TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_attempt_ip_time ON attack_attempts(source_ip,timestamp);
CREATE INDEX IF NOT EXISTS idx_events_ip_time ON events(source_ip,timestamp);
CREATE INDEX IF NOT EXISTS idx_alert_time ON alerts(created_at);
"""
PG_SCHEMA = [
"CREATE TABLE IF NOT EXISTS events(id BIGSERIAL PRIMARY KEY, timestamp TEXT NOT NULL, event_type TEXT NOT NULL, source_ip TEXT, username TEXT, message TEXT)",
"CREATE TABLE IF NOT EXISTS alerts(id BIGSERIAL PRIMARY KEY, created_at TEXT NOT NULL, source_ip TEXT, type TEXT NOT NULL, severity TEXT NOT NULL, message TEXT NOT NULL, action TEXT, acknowledged INTEGER DEFAULT 0)",
"CREATE TABLE IF NOT EXISTS blocked_ips(id BIGSERIAL PRIMARY KEY, ip TEXT UNIQUE NOT NULL, detection_type TEXT, failed_attempts INTEGER DEFAULT 0, reason TEXT, blocked_at TEXT NOT NULL, source TEXT NOT NULL, active INTEGER DEFAULT 1, blocked_until TEXT)",
"ALTER TABLE blocked_ips ADD COLUMN IF NOT EXISTS blocked_until TEXT",
"CREATE TABLE IF NOT EXISTS attack_attempts(id BIGSERIAL PRIMARY KEY, timestamp TEXT NOT NULL, source_ip TEXT NOT NULL, username TEXT, outcome TEXT NOT NULL, event_id BIGINT)",
"CREATE TABLE IF NOT EXISTS system_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)",
"CREATE TABLE IF NOT EXISTS client_ip_lockouts(ip TEXT PRIMARY KEY, strike_count INTEGER NOT NULL DEFAULT 0, blocked_until TEXT, updated_at TEXT NOT NULL)",
"CREATE TABLE IF NOT EXISTS block_history(id BIGSERIAL PRIMARY KEY, ip TEXT NOT NULL, action TEXT NOT NULL, reason TEXT, source TEXT, timestamp TEXT NOT NULL)",
"CREATE INDEX IF NOT EXISTS idx_attempt_ip_time ON attack_attempts(source_ip,timestamp)",
"CREATE INDEX IF NOT EXISTS idx_events_ip_time ON events(source_ip,timestamp)",
"CREATE INDEX IF NOT EXISTS idx_alert_time ON alerts(created_at)",
]

class Row(dict):
    def __getitem__(self, key):
        if isinstance(key, int): return list(self.values())[key]
        return super().__getitem__(key)

class PGCursor:
    def __init__(self, cursor, lastrowid=None): self._c=cursor; self.lastrowid=lastrowid; self.rowcount=cursor.rowcount
    def fetchone(self):
        r=self._c.fetchone(); return Row(r) if r is not None else None
    def fetchall(self): return [Row(r) for r in self._c.fetchall()]

# Tables whose primary key is not "id"; RETURNING id would fail on them.
_NO_ID_TABLES = {"client_ip_lockouts", "system_settings"}

def _needs_returning_id(sql):
    m = re.match(r'\s*INSERT\s+INTO\s+(\w+)', sql, re.I)
    if not m or re.search(r'\bRETURNING\b', sql, re.I):
        return False
    return m.group(1).lower() not in _NO_ID_TABLES

_pool = None

def _get_pool(url):
    """Small shared pool. Supabase session pooler allows only ~15 clients in total."""
    global _pool
    if _pool is None:
        from psycopg_pool import ConnectionPool
        from psycopg.rows import dict_row
        _pool = ConnectionPool(url, min_size=1, max_size=5, timeout=15, open=True,
                               kwargs={"row_factory": dict_row, "connect_timeout": 10})
    return _pool

class PGConnection:
    def __init__(self, conn, pool=None): self._c=conn; self._pool=pool
    def execute(self, sql, params=()):
        sql=sql.replace('INSERT OR REPLACE INTO system_settings','INSERT INTO system_settings')
        sql=re.sub(r'\?', '%s', sql)
        add_returning=_needs_returning_id(sql)
        cur=self._c.cursor()
        if add_returning: sql += ' RETURNING id'
        cur.execute(sql, params)
        last=None
        if add_returning:
            row=cur.fetchone(); last=row['id'] if row else None
        return PGCursor(cur,last)
    def executemany(self, sql, seq):
        sql=sql.replace('INSERT OR REPLACE INTO system_settings','INSERT INTO system_settings ON CONFLICT(key) DO UPDATE SET value=EXCLUDED.value')
        sql=re.sub(r'\?', '%s', sql)
        cur=self._c.cursor(); cur.executemany(sql,seq); return PGCursor(cur)
    def commit(self): self._c.commit()
    def close(self):
        if self._pool is not None:
            self._pool.putconn(self._c)  # back to pool; open transaction is rolled back
        else:
            self._c.close()

def get_db(path=None):
    url=os.getenv('DATABASE_URL')
    if url and not path:
        pool = _get_pool(url)
        return PGConnection(pool.getconn(), pool)
    db=sqlite3.connect(path or os.getenv('DATABASE_PATH','data/minisoc.db'), timeout=10)
    db.row_factory=sqlite3.Row
    return db

def init_db(path=None):
    url=os.getenv('DATABASE_URL')
    if url and not path:
        import psycopg
        with psycopg.connect(url, connect_timeout=10) as db:
            with db.cursor() as cur:
                for statement in PG_SCHEMA: cur.execute(statement)
        return
    target=Path(path or os.getenv('DATABASE_PATH','data/minisoc.db'))
    target.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(target); db.executescript(SQLITE_SCHEMA)
    cols=[r[1] for r in db.execute("PRAGMA table_info(blocked_ips)").fetchall()]
    if "blocked_until" not in cols: db.execute("ALTER TABLE blocked_ips ADD COLUMN blocked_until TEXT")
    db.commit(); db.close()
