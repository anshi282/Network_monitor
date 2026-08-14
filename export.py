"""
export.py
Exports all historical metrics from SQLite to a CSV file.
"""

import csv
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path("data/netwatch.db")


def export_to_csv() -> str:
    """
    Export all metrics from the netwatch database to a timestamped CSV file.
    Returns the path to the generated file.
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = Path(f"netwatch_export_{timestamp}.csv")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute(
        "SELECT host, status, latency, packet_loss, timestamp FROM metrics ORDER BY timestamp DESC"
    )
    rows = cur.fetchall()
    conn.close()

    with open(output_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Host", "Status", "Latency (ms)", "Packet Loss (%)", "Timestamp"])
        writer.writerows(rows)

    return str(output_path)
