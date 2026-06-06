-- ============================================================
-- Index Constituent Tracker — Survivorship Bias Free
-- Run this DDL in your TradeEntry PostgreSQL database
-- ============================================================

-- TABLE 1: idx_index — Master list of indices
CREATE TABLE IF NOT EXISTS idx_index (
    idx_id          SERIAL PRIMARY KEY,
    canonical_name  TEXT NOT NULL UNIQUE,
    description     TEXT,
    stock_count     INT,
    created_at      TIMESTAMP DEFAULT NOW()
);

INSERT INTO idx_index (canonical_name, description, stock_count) VALUES
    ('NIFTY 50',            'Top 50 by free-float mcap',           50),
    ('NIFTY NEXT 50',       'Stocks 51-100 by free-float mcap',    50),
    ('NIFTY 100',           'Top 100 by free-float mcap',         100),
    ('NIFTY 200',           'Top 200 by free-float mcap',         200),
    ('NIFTY 500',           'Top 500 by free-float mcap',         500),
    ('NIFTY MIDCAP 50',     'Midcap 50',                           50),
    ('NIFTY MIDCAP 100',    'Midcap 100',                         100),
    ('NIFTY MIDCAP 150',    'Midcap 150',                         150),
    ('NIFTY SMALLCAP 50',   'Smallcap 50',                         50),
    ('NIFTY SMALLCAP 100',  'Smallcap 100',                       100),
    ('NIFTY SMALLCAP 250',  'Smallcap 250',                       250),
    ('NIFTY MICROCAP 250',  'Microcap 250',                       250),
    ('NIFTY LARGEMIDCAP 250','Largemidcap 250',                   250),
    ('NIFTY MIDSMALLCAP 400','Midsmallcap 400',                   400),
    ('NIFTY TOTAL MARKET',  'Total market index',                 NULL)
ON CONFLICT (canonical_name) DO NOTHING;


-- TABLE 2: idx_alias — Index name changes over time
CREATE TABLE IF NOT EXISTS idx_alias (
    alias_id        SERIAL PRIMARY KEY,
    idx_id          INT NOT NULL REFERENCES idx_index(idx_id),
    old_name        TEXT NOT NULL,
    valid_from      DATE,
    valid_to        DATE,
    UNIQUE (old_name, valid_from)
);

-- CNX → NIFTY rebrand (Jan 2016)
INSERT INTO idx_alias (idx_id, old_name, valid_from, valid_to) VALUES
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 50'),
        'CNX NIFTY',        '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 50'),
        'S&P CNX NIFTY',    '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY NEXT 50'),
        'CNX NIFTY JUNIOR',  '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 100'),
        'CNX 100',           '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 100'),
        'S&P CNX 100',       '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 200'),
        'CNX 200',           '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 500'),
        'CNX 500',           '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY 500'),
        'S&P CNX 500',       '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY MIDCAP 50'),
        'CNX MIDCAP',        '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY MIDCAP 100'),
        'CNX MIDCAP 100',    '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY SMALLCAP 100'),
        'CNX SMALLCAP',      '2000-01-01', '2016-01-31'),
    ((SELECT idx_id FROM idx_index WHERE canonical_name='NIFTY SMALLCAP 100'),
        'S&P CNX SMALLCAP',  '2000-01-01', '2016-01-31')
ON CONFLICT DO NOTHING;


-- TABLE 3: idx_constituent — Historical index membership (CORE)
CREATE TABLE IF NOT EXISTS idx_constituent (
    constituent_id  SERIAL PRIMARY KEY,
    idx_id          INT NOT NULL REFERENCES idx_index(idx_id),
    as_of_date      DATE NOT NULL,
    symbol          TEXT NOT NULL,
    security_name   TEXT,
    industry        TEXT,
    close_price     NUMERIC(12,2),
    index_mcap_cr   NUMERIC(14,2),
    weightage_pct   NUMERIC(6,4),
    UNIQUE (idx_id, as_of_date, symbol)
);

CREATE INDEX IF NOT EXISTS ix_constituent_symbol
    ON idx_constituent (symbol, as_of_date);
CREATE INDEX IF NOT EXISTS ix_constituent_date
    ON idx_constituent (idx_id, as_of_date);


-- TABLE 4: idx_symbol_alias — Stock symbol renames
CREATE TABLE IF NOT EXISTS idx_symbol_alias (
    sym_alias_id    SERIAL PRIMARY KEY,
    old_symbol      TEXT NOT NULL,
    new_symbol      TEXT NOT NULL,
    effective_date  DATE,
    reason          TEXT,    -- RENAME, MERGER, DEMERGER, DELISTED
    UNIQUE (old_symbol, effective_date)
);

INSERT INTO idx_symbol_alias (old_symbol, new_symbol, effective_date, reason) VALUES
    ('SESAGOA',     'VEDL',         '2015-06-01', 'MERGER'),
    ('CAIRN',       'VEDL',         '2017-04-01', 'MERGER'),
    ('MCDOWELL-N',  'UBBL',         '2013-07-01', 'RENAME'),
    ('RANBAXY',     'SUNPHARMA',    '2015-03-01', 'MERGER'),
    ('ABIRLANUVO',  'ABCAPITAL',    '2017-07-01', 'DEMERGER'),
    ('CROMPGREAV',  'CROMPTON',     '2016-10-01', 'DEMERGER'),
    ('TATAGLOBAL',  'TATACONSUM',   '2020-02-01', 'RENAME'),
    ('IDEA',        'VI',           '2018-09-01', 'MERGER'),
    ('JPASSOCIAT',  'JAYPEE',       '2014-01-01', 'RENAME'),
    ('RCOM',        'RCOM',         '2020-12-01', 'DELISTED')
ON CONFLICT DO NOTHING;


-- OPTIONAL: Add nse_symbol column to scr_master for JOIN
-- ALTER TABLE scr_master ADD COLUMN IF NOT EXISTS nse_symbol TEXT;
-- UPDATE scr_master SET nse_symbol = mname WHERE typ = 0;


-- VIEW: Convenient lookup with alias resolution
CREATE OR REPLACE VIEW v_index_constituent AS
SELECT
    ii.canonical_name   AS index_name,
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
LEFT JOIN LATERAL (
    SELECT new_symbol
    FROM idx_symbol_alias
    WHERE old_symbol = ic.symbol
      AND effective_date <= CURRENT_DATE
    ORDER BY effective_date DESC
    LIMIT 1
) sa ON TRUE;


-- ============================================================
-- SAMPLE QUERIES
-- ============================================================

-- Q1: How many indices was RELIANCE part of on 1 Jan 2015?
-- SELECT ii.canonical_name, ic.as_of_date, ic.weightage_pct
-- FROM idx_constituent ic
-- JOIN idx_index ii ON ii.idx_id = ic.idx_id
-- WHERE ic.symbol = 'RELIANCE'
--   AND ic.as_of_date = (
--       SELECT MAX(as_of_date) FROM idx_constituent
--       WHERE symbol = 'RELIANCE' AND as_of_date <= '2015-01-01'
--   );

-- Q2: NIFTY 500 constitution in Jan 2014
-- SELECT ic.symbol, ic.security_name, ic.weightage_pct
-- FROM idx_constituent ic
-- JOIN idx_index ii ON ii.idx_id = ic.idx_id
-- WHERE ii.canonical_name = 'NIFTY 500'
--   AND ic.as_of_date BETWEEN '2014-01-01' AND '2014-01-31'
-- ORDER BY ic.weightage_pct DESC;

-- Q3: Join with scr_master for backtest universe
-- SELECT sm.masid, ic.symbol, ic.close_price
-- FROM idx_constituent ic
-- JOIN idx_index ii ON ii.idx_id = ic.idx_id
-- JOIN scr_master sm ON sm.mname = ic.symbol AND sm.typ = 0
-- WHERE ii.canonical_name = 'NIFTY 100'
--   AND ic.as_of_date <= '2015-01-15'
-- ORDER BY ic.weightage_pct DESC;
