import sqlite3, threading
from . import config
_lock = threading.RLock()
_conn = None

def conn():
    global _conn
    if _conn is None:
        import os; os.makedirs(config.DATA_DIR, exist_ok=True)
        _conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.executescript('''
        CREATE TABLE IF NOT EXISTS channels(key TEXT, source TEXT, name TEXT, PRIMARY KEY(key, source));
        CREATE TABLE IF NOT EXISTS programmes(key TEXT, source TEXT, prio INT, start INT, stop INT,
            title TEXT, sub TEXT, descr TEXT);
        CREATE INDEX IF NOT EXISTS ix_p ON programmes(key, start);
        CREATE TABLE IF NOT EXISTS favorites(key TEXT PRIMARY KEY, pos INT);
        CREATE TABLE IF NOT EXISTS imports(source TEXT PRIMARY KEY, ts INT, channels INT,
            programmes INT, first INT, last INT, error TEXT);
        CREATE TABLE IF NOT EXISTS info_cache(k TEXT PRIMARY KEY, data TEXT, ts INT);
        ''')
    return _conn

def q(sql, args=()):
    with _lock: return conn().execute(sql, args).fetchall()

def x(sql, args=()):
    with _lock:
        c = conn().execute(sql, args); conn().commit(); return c

def prune(names):
    ph = ",".join("?" * len(names)) or "''"
    with _lock:
        c = conn()
        for t in ("programmes", "channels", "imports"):
            c.execute(f"DELETE FROM {t} WHERE source NOT IN ({ph})", list(names))
        c.commit()
