import sqlite3
import pandas as pd
from sqlalchemy import create_engine

# PostgreSQL VPS connection
pg_engine = create_engine(
    "postgresql+psycopg2://postgres:tedb@103.178.166.188:5432/tedb"
)

# SQLite database
sqlite_db = r"D:\RUDRA_PRASAD\Indices\indices_sqlite\index_tracker.db"

print("Loading scr_master from PostgreSQL...")

# Read PostgreSQL table in chunks
sqlite_conn = sqlite3.connect(sqlite_db)

first_chunk = True
total_rows = 0

for chunk in pd.read_sql(
    "SELECT * FROM scr_master",
    pg_engine,
    chunksize=5000
):
    chunk.to_sql(
        "scr_master",
        sqlite_conn,
        if_exists="replace" if first_chunk else "append",
        index=False
    )

    total_rows += len(chunk)
    print(f"Loaded {total_rows} rows")

    first_chunk = False

print("scr_master copied successfully.")

# Add nse_symbol column
cur = sqlite_conn.cursor()

columns = [
    row[1]
    for row in cur.execute("PRAGMA table_info(scr_master)")
]

if "nse_symbol" not in columns:
    cur.execute(
        "ALTER TABLE scr_master ADD COLUMN nse_symbol TEXT"
    )
    print("nse_symbol column added")
else:
    print("nse_symbol column already exists")

# Update values
cur.execute("""
    UPDATE scr_master
    SET nse_symbol = mname
    WHERE typ = 0
""")

print("Rows updated:", sqlite_conn.total_changes)

sqlite_conn.commit()
sqlite_conn.close()

print("Done.")