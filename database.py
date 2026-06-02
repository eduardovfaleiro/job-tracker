import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "jobs.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT NOT NULL,
                role TEXT NOT NULL,
                url TEXT DEFAULT '',
                description TEXT DEFAULT '',
                status TEXT DEFAULT 'salva',
                referral_requested INTEGER DEFAULT 0,
                recruiter_message TEXT DEFAULT '',
                resume_file TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now')),
                applied_at TEXT DEFAULT '',
                tokens_used INTEGER DEFAULT 0
            )
        """)
        # migrate existing tables that don't have tokens_used yet
        try:
            conn.execute("ALTER TABLE jobs ADD COLUMN tokens_used INTEGER DEFAULT 0")
        except Exception:
            pass
        conn.commit()
