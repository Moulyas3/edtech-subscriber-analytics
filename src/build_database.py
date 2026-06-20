"""Load the CSV tables into a SQLite database.

The database is what the SQL files in sql/queries/ run against, and it gives
anyone exploring the project a single file they can open in any SQLite client.
It is rebuilt from the CSVs each time, so it is treated as a generated artifact
and kept out of version control.

Run with:  python -m src.build_database
"""

from __future__ import annotations

import sqlite3

import pandas as pd

from src import config

# Table name in the database mapped to the CSV that fills it.
TABLES = {
    "users": config.USERS_CSV,
    "subscriptions": config.SUBSCRIPTIONS_CSV,
    "payments": config.PAYMENTS_CSV,
    "monthly_activity": config.ACTIVITY_CSV,
}


def build() -> dict:
    """Create the database from schema.sql and load every table. Returns row counts."""
    config.ensure_dirs()
    schema_sql = (config.SQL_DIR / "schema.sql").read_text(encoding="utf-8")

    # Start from a clean file so reruns are deterministic.
    if config.DB_PATH.exists():
        config.DB_PATH.unlink()

    counts = {}
    conn = sqlite3.connect(config.DB_PATH)
    try:
        conn.executescript(schema_sql)
        for table, csv_path in TABLES.items():
            frame = pd.read_csv(csv_path)
            # Append into the table the schema already defined, so the column
            # types and indexes from schema.sql are kept.
            frame.to_sql(table, conn, if_exists="append", index=False)
            counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        conn.commit()
    finally:
        conn.close()
    return counts


if __name__ == "__main__":
    row_counts = build()
    print("Database built at", config.DB_PATH)
    for name, count in row_counts.items():
        print(f"  {name:18s}: {count} rows")
