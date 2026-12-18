import sqlite3
from pathlib import Path

def get_connection(db_path: str | Path) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn 

def init_db(db_path: str | Path) -> None:
    conn = get_connection(db_path)
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS invoices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    external_id TEXT NOT NULL UNIQUE,
                    client_name TEXT NOT NULL,
                    original_amount TEXT NOT NULL,
                    original_currency TEXT NOT NULL,
                    fx_rate TEXT NOT NULL,
                    amount_usd TEXT NOT NULL,
                    description TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )
    finally:
        conn.close()
