import sqlite3
import json
import os
from datetime import datetime, timezone

DB_PATH = os.environ.get("DB_PATH", "trips.db")


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS trips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            destination TEXT NOT NULL,
            num_days INTEGER NOT NULL,
            budget_tier TEXT NOT NULL,
            itinerary_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def save_trip(destination: str, num_days: int, budget_tier: str, itinerary: dict) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute(
        "INSERT INTO trips (destination, num_days, budget_tier, itinerary_json, created_at) VALUES (?, ?, ?, ?, ?)",
        (destination, num_days, budget_tier, json.dumps(itinerary), datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    trip_id = cur.lastrowid
    conn.close()
    return trip_id


def get_trip(trip_id: int):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    conn.close()
    if row is None:
        return None
    result = dict(row)
    result["itinerary_json"] = json.loads(result["itinerary_json"])
    return result
