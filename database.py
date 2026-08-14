"""
database.py
SQLite storage for historical ping metrics, used for the
latency history sparkline / graph.
"""

import sqlite3
from pathlib import Path

DB_PATH = Path("data/netwatch.db")


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db() -> None:
    conn = _connect()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            host TEXT NOT NULL,
            status TEXT NOT NULL,
            latency REAL,
            packet_loss REAL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()


def save_metric(host: str, status: str, latency, packet_loss: float) -> None:
    conn = _connect()
    conn.execute(
        """
        INSERT INTO metrics (host, status, latency, packet_loss)
        VALUES (?, ?, ?, ?)
        """,
        (host, status, latency, packet_loss),
    )
    conn.commit()
    conn.close()


def get_history(host: str, limit: int = 20) -> list[float]:
    """Return the last `limit` latency readings for a host, oldest first."""
    conn = _connect()
    cur = conn.execute(
        """
        SELECT latency FROM metrics
        WHERE host = ? AND latency IS NOT NULL
        ORDER BY id DESC
        LIMIT ?
        """,
        (host, limit),
    )
    rows = [row[0] for row in cur.fetchall()]
    conn.close()
    return list(reversed(rows))


def prune_old(keep: int = 5000) -> None:
    """Keep the metrics table from growing forever."""
    conn = _connect()
    conn.execute(
        """
        DELETE FROM metrics WHERE id NOT IN (
            SELECT id FROM metrics ORDER BY id DESC LIMIT ?
        )
        """,
        (keep,),
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    save_metric("google.com", "UP", 22.4, 0.0)
    print(get_history("google.com"))
