# 📚 Indices Project

## 🌟 Overview
The **Indices** project is a lightweight data‑pipeline and analysis toolkit for financial index constituents. It provides:
- **PDF/CSV extraction** of index constituent data using `pdfplumber` and `camelot-py`.
- **Data cleaning & enrichment** with `pandas`.
- **SQLite storage** of cleaned tables.
- **SQL view definitions** for convenient querying of the latest constituent information.
- **Example queries** that answer typical research questions (e.g., *how many indices does a symbol belong to on a given date?*).

The repository is intentionally minimal – it contains only the core scripts, a small SQLite schema, and a test suite.

---

## 📂 Directory Structure
```
Indices/
├─ csv_files/               # Extracted CSV files (generated)
├─ indices_sqlite/          # SQLite database and schema files
├─ nifity_indices_download/ # Raw PDF/ZIP downloads (optional)
├─ requirements.txt         # Python dependencies
├─ sql_testing.txt          # Example SQL view creation & test queries
└─ README.md                # THIS FILE
```

---

## 📦 Requirements
The project relies on the following Python packages (see `requirements.txt`):

```text
pandas>=2.2.0
pdfplumber
camelot-py[cv]   # optional – remove if you never need the fallback
requests
```

> **Note:** `camelot-py[cv]` pulls in OpenCV which may need additional system libraries on Windows. If you never need PDF fallback extraction, you can omit this optional dependency.

---

## 🛠️ Setup & Installation
1. **Clone the repository** (or copy the folder to your workspace).
2. **Create a virtual environment** (recommended):
   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   ```
3. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
4. **(Optional) Download raw PDFs** into `nifity_indices_download/` if you want to re‑run the extraction pipeline.

---

## 📊 Data Extraction Workflow
1. **Download source PDFs** (e.g., from NSE/BSE websites) and place them in `nifity_indices_download/`.
2. **Run the extraction script** (not included here but typical steps):
   - Use `pdfplumber` for simple text extraction.
   - Fall back to `camelot-py` for tabular PDFs.
   - Convert each extracted table to a Pandas `DataFrame`.
   - Clean column names, handle missing values, and add a `download_date` column.
   - Write each DataFrame to CSV under `csv_files/`.
   - Load CSVs into SQLite tables inside `indices_sqlite/`.
3. **Refresh the SQLite DB** whenever new PDFs are added.

---

## 🗄️ SQLite Schema & Views
The file `sql_testing.txt` contains a full example of creating a view that always surfaces the **most recent** constituent data for each index symbol.

### Important view
```sql
CREATE VIEW v_index_constituent AS
SELECT
    ii.canonical_name AS index_name,
    ic.as_of_date,
    ic.symbol,
    COALESCE(isa.new_symbol, ic.symbol) AS current_symbol,
    ic.security_name,
    ic.industry,
    ic.close_price,
    ic.index_mcap_cr,
    ic.weightage_pct
FROM idx_constituent ic
JOIN idx_index ii ON ii.idx_id = ic.idx_id
LEFT JOIN idx_symbol_alias isa ON isa.old_symbol = ic.symbol;
```
This view:
- Joins the **constituent** table with the **index** master table.
- Applies symbol aliasing so that renamed securities are reflected.
- Exposes the latest `as_of_date` per symbol via the surrounding query logic (see example below).

---

## 🧪 Example Queries (from `sql_testing.txt`)
### 1. List a sample of the view
```sql
SELECT * FROM v_index_constituent LIMIT 100;
```

### 2. How many indices was **RELIANCE** part of on **1 Jan 2015**?
```sql
SELECT
    ii.canonical_name,
    ic.as_of_date,
    ic.weightage_pct
FROM idx_constituent ic
JOIN idx_index ii ON ii.idx_id = ic.idx_id
WHERE ic.symbol = 'RELIANCE'
  AND ic.as_of_date = (
      SELECT MAX(as_of_date)
      FROM idx_constituent
      WHERE symbol = 'RELIANCE'
        AND as_of_date <= '2015-01-01'
  )
ORDER BY ii.canonical_name;
```

### 3.Query 3 — Track a stock's full index membership history
```sql
SELECT ii.canonical_name, ic.as_of_date,
       ic.weightage_pct, ic.close_price
FROM idx_constituent ic
JOIN idx_index ii ON ii.idx_id = ic.idx_id
WHERE ic.symbol = 'RELIANCE'
ORDER BY ic.as_of_date, ii.canonical_name;
```

## 4 Query 4 — Which stocks entered/exited an index between two dates?   mark(ouput shows only removed record ,no added record)

```sql
SELECT 'ADDED' AS action, c.symbol
FROM (
    SELECT symbol
    FROM idx_constituent ic
    JOIN idx_index ii ON ii.idx_id = ic.idx_id
    WHERE ii.canonical_name = 'NIFTY 100'
      AND ic.as_of_date = '28-08-2014'
) c
LEFT JOIN (
    SELECT symbol
    FROM idx_constituent ic
    JOIN idx_index ii ON ii.idx_id = ic.idx_id
    WHERE ii.canonical_name = 'NIFTY 100'
      AND ic.as_of_date = '28-02-2014'
) p
ON p.symbol = c.symbol
WHERE p.symbol IS NULL

UNION ALL

SELECT 'REMOVED' AS action, p.symbol
FROM (
    SELECT symbol
    FROM idx_constituent ic
    JOIN idx_index ii ON ii.idx_id = ic.idx_id
    WHERE ii.canonical_name = 'NIFTY 100'
      AND ic.as_of_date = '28-02-2014'
) p
LEFT JOIN (
    SELECT symbol
    FROM idx_constituent ic
    JOIN idx_index ii ON ii.idx_id = ic.idx_id
    WHERE ii.canonical_name = 'NIFTY 100'
      AND ic.as_of_date = '28-08-2014'
) c
ON c.symbol = p.symbol
WHERE c.symbol IS NULL;

```

## 5. Backtest universe: join with scr_master

```sql
SELECT sm.masid, sm.mname, ic.symbol, ic.close_price, ic.weightage_pct
FROM idx_constituent ic
JOIN idx_index ii ON ii.idx_id = ic.idx_id
JOIN scr_master sm ON sm.mname = ic.symbol
WHERE ii.canonical_name = 'NIFTY 100'
  AND ic.as_of_date = (
      SELECT MAX(as_of_date)
      FROM idx_constituent ic2
      JOIN idx_index ii2 ON ii2.idx_id = ic2.idx_id
      WHERE ii2.canonical_name = 'NIFTY 100'
        AND ic2.as_of_date <= '2015-01-15'
  )
ORDER BY ic.weightage_pct DESC;
```

## 6  Available snapshot dates for an index
```sql
SELECT DISTINCT ic.as_of_date, COUNT(*) AS stock_count
FROM idx_constituent ic
JOIN idx_index ii ON ii.idx_id = ic.idx_id
WHERE ii.canonical_name = 'NIFTY 100'
GROUP BY ic.as_of_date
ORDER BY ic.as_of_date;

```
The query pulls the latest snapshot **on or before** the target date and returns the indices where the symbol appears.

---

## 🚀 Getting Started with Queries
1. Open the SQLite database (e.g., `indices_sqlite/indices.db`).
2. Run the view creation script from `sql_testing.txt` – you can execute the whole file in any SQLite client.
3. Execute the example queries or craft your own using the `v_index_constituent` view.


