import sqlite3
import pandas as pd
from pathlib import Path

# ============================================================
# CONFIG
# ============================================================

DB_FILE = "index_tracker.db"

CSV_FOLDER = r"d:/RUDRA_PRASAD/sqlite/2026_csv"

# ============================================================
# INDEX NAME MAP
# ============================================================

INDEX_NAME_MAP = {
    "CNX 100": "NIFTY 100",
    "S&P CNX 100": "NIFTY 100",

    "CNX 200": "NIFTY 200",

    "CNX 500": "NIFTY 500",

    "CNX NIFTY": "NIFTY 50",

    "CNX NIFTY JUNIOR": "NIFTY NEXT 50",

    "CNX MIDCAP": "NIFTY MIDCAP 50",

    "CNX MIDCAP 100": "NIFTY MIDCAP 100",

    "CNX SMALLCAP": "NIFTY SMALLCAP 100",
}


def resolve_index_name(name):
    return INDEX_NAME_MAP.get(name, name)


# ============================================================
# CREATE TABLES
# ============================================================

def create_tables(conn):

    # Full schema derived from index_tracker_ddl.sql, adapted for SQLite
    schema_sql = """
CREATE TABLE IF NOT EXISTS idx_index (
    idx_id INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_name TEXT NOT NULL UNIQUE,
    description TEXT,
    stock_count INTEGER,
    Launch_Date TEXT,
    Base_value REAL,
    Calculation_Frequency TEXT,
    Index_Rebalancing TEXT
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS idx_alias (
    alias_id INTEGER PRIMARY KEY AUTOINCREMENT,
    idx_id INTEGER NOT NULL REFERENCES idx_index(idx_id),
    old_name TEXT NOT NULL,
    valid_from TEXT,
    valid_to TEXT,
    UNIQUE(old_name, valid_from)
);

CREATE TABLE IF NOT EXISTS idx_constituent (
    constituent_id INTEGER PRIMARY KEY AUTOINCREMENT,
    idx_id INTEGER NOT NULL REFERENCES idx_index(idx_id),
    as_of_date TEXT NOT NULL,
    symbol TEXT NOT NULL,
    security_name TEXT,
    industry TEXT,
    close_price REAL,
    index_mcap_cr REAL,
    weightage_pct REAL,
    UNIQUE(idx_id, as_of_date, symbol)
);

CREATE INDEX IF NOT EXISTS ix_constituent_symbol ON idx_constituent(symbol, as_of_date);
CREATE INDEX IF NOT EXISTS ix_constituent_date ON idx_constituent(idx_id, as_of_date);

CREATE TABLE IF NOT EXISTS idx_symbol_alias (
    sym_alias_id INTEGER PRIMARY KEY AUTOINCREMENT,
    old_symbol TEXT NOT NULL,
    new_symbol TEXT NOT NULL,
    effective_date TEXT,
    reason TEXT,
    UNIQUE(old_symbol, effective_date)
);

CREATE VIEW IF NOT EXISTS v_index_constituent AS
SELECT
    ii.canonical_name AS index_name,
    ic.as_of_date,
    ic.symbol,
    COALESCE(sa.new_symbol, ic.symbol) AS current_symbol,
    ic.security_name,
    ic.industry,
    ic.close_price,
    ic.index_mcap_cr,
    ic.weightage_pct
FROM idx_constituent ic
JOIN idx_index ii ON ii.idx_id = ic.idx_id
LEFT JOIN idx_symbol_alias sa ON sa.old_symbol = ic.symbol
    AND sa.effective_date <= date('now')
ORDER BY sa.effective_date DESC;
"""
    conn.executescript(schema_sql)

    conn.commit()


# ============================================================
# POPULATE STATIC DATA
# ============================================================

def populate_static_data(conn):
    # Pre-populate index names with description and stock count
    index_data = [
        ("NIFTY 50", "Top 50 by free-float mcap", 50),
        ("NIFTY NEXT 50", "Stocks 51-100 by free-float mcap", 50),
        ("NIFTY 100", "Top 100 by free-float mcap", 100),
        ("NIFTY 200", "Top 200 by free-float mcap", 200),
        ("NIFTY 500", "Top 500 by free-float mcap", 500),
        ("NIFTY MIDCAP 50", "Midcap 50", 50),
        ("NIFTY MIDCAP 100", "Midcap 100", 100),
        ("NIFTY MIDCAP 150", "Midcap 150", 150),
        ("NIFTY SMALLCAP 50", "Smallcap 50", 50),
        ("NIFTY SMALLCAP 100", "Smallcap 100", 100),
        ("NIFTY SMALLCAP 250", "Smallcap 250", 250),
        ("NIFTY MICROCAP 250", "Microcap 250", 250),
        ("NIFTY LARGEMIDCAP 250", "Largemidcap 250", 250),
        ("NIFTY MIDSMALLCAP 400", "Midsmallcap 400", 400),
        ("NIFTY TOTAL MARKET", "Total market index", None)
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO idx_index (canonical_name, description, stock_count) VALUES (?,?,?)",
        index_data
    )


    # Insert index alias data from DDL
    alias_sql = """
INSERT OR IGNORE INTO idx_alias (idx_id, old_name, valid_from, valid_to) VALUES
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 50'), 'CNX NIFTY', '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 50'), 'S&P CNX NIFTY', '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY NEXT 50'), 'CNX NIFTY JUNIOR', '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 100'), 'CNX 100', '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 100'), 'S&P CNX 100', '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 200'), 'CNX 200', '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 500'), 'CNX 500', '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 500'), 'S&P CNX 500', '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY MIDCAP 50'), 'CNX MIDCAP', '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY MIDCAP 100'), 'CNX MIDCAP 100', '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY SMALLCAP 100'), 'CNX SMALLCAP', '2000-01-01', '2016-01-31')
ON CONFLICT DO NOTHING;
"""
    conn.executescript(alias_sql)

    # Insert symbol alias data
    symbol_alias_sql = """
INSERT OR IGNORE INTO idx_symbol_alias (old_symbol, new_symbol, effective_date, reason) VALUES
    ('SESAGOA', 'VEDL', '2015-06-01', 'MERGER'),
    ('CAIRN', 'VEDL', '2017-04-01', 'MERGER'),
    ('MCDOWELL-N', 'UBBL', '2013-07-01', 'RENAME'),
    ('RANBAXY', 'SUNPHARMA', '2015-03-01', 'MERGER'),
    ('ABIRLANUVO', 'ABCAPITAL', '2017-07-01', 'DEMERGER'),
    ('CROMPGREAV', 'CROMPTON', '2016-10-01', 'DEMERGER'),
    ('TATAGLOBAL', 'TATACONSUM', '2020-02-01', 'RENAME'),
    ('IDEA', 'VI', '2018-09-01', 'MERGER'),
    ('JPASSOCIAT', 'JAYPEE', '2014-01-01', 'RENAME')
ON CONFLICT DO NOTHING;
"""
    conn.executescript(symbol_alias_sql)
    conn.commit()

# GET INDEX ID
# ============================================================

def get_index_id(conn, index_name):

    cur = conn.cursor()

    cur.execute("""
        SELECT idx_id
        FROM idx_index
        WHERE canonical_name=?
    """, (index_name,))

    row = cur.fetchone()

    if row:
        return row[0]

    cur.execute("""
        INSERT INTO idx_index(canonical_name)
        VALUES(?)
    """, (index_name,))

    conn.commit()

    return cur.lastrowid


# ============================================================
# LOAD ONE CSV
# ============================================================

def load_csv(csv_file):

    print(f"\nReading {csv_file.name}")

    df = pd.read_csv(csv_file)

    print("Rows:", len(df))

    return df


# ============================================================
# INSERT DATA
# ============================================================

def insert_csv(conn, df):

    inserted = 0

    for _, row in df.iterrows():

        canonical = resolve_index_name(
            str(row["Index Name"]).strip()
        )

        idx_id = get_index_id(conn, canonical)

        try:

            conn.execute("""
            INSERT OR IGNORE INTO idx_constituent
            (
                idx_id,
                as_of_date,
                symbol,
                security_name,
                industry,
                close_price,
                index_mcap_cr,
                weightage_pct
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                idx_id,
                row["Date"],
                row["Symbol"],
                row["Security Name"],
                row["Industry"],
                row["Close Price"],
                row["Index MCap(Rs. Crores)"],
                row["Weightage(%)"]
            ))

            inserted += 1

        except Exception as e:
            print("ERROR:", e)

    conn.commit()

    print("Inserted:", inserted)


# ============================================================
# PROCESS ALL CSV FILES
# ============================================================

def process_folder():

    conn = sqlite3.connect(DB_FILE)

    create_tables(conn)

    csv_files = sorted(
        Path(CSV_FOLDER).glob("*.csv"))

    print("CSV Files Found:", len(csv_files))

    for csv_file in csv_files:

        df = load_csv(csv_file)

        insert_csv(conn, df)

    # After all index rows are present, populate static alias data
    populate_static_data(conn)

    conn.close()

    print("\nDONE")
    print("Database:", DB_FILE)


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    process_folder()