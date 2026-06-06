# pdf_to_csv.py
"""Convert index PDFs to CSV with added Date and Index Name columns.

For each PDF in the specified folder a CSV with the same base name is created.
The script expects the PDF to contain:
- a date on the right side of the first page in the format "Month DD, YYYY"
- a table with the columns Symbol, Security Name, Industry, Close Price, Index MCap(Rs. Crores), Weightage(%)

The generated CSV has the header:
Date,Index Name,Symbol,Security Name,Industry,Close Price,Index MCap(Rs. Crores),Weightage(%)
"""

import argparse
import logging
import re
from datetime import datetime
from pathlib import Path

import pandas as pd
import pdfplumber

# ---------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------

def extract_date_from_pdf(pdf_path: Path) -> str:
    """Return date string in DD‑MM‑YYYY format.

    The function scans the text of the first page for a pattern like
    "August 30, 2013" (case‑insensitive) and converts it to "30-08-2013".
    """
    with pdfplumber.open(pdf_path) as pdf:
        first_page = pdf.pages[0]
        text = first_page.extract_text() or ""
        # Look for Month Day, Year
        match = re.search(
            r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(\d{4})",
            text,
            re.IGNORECASE,
        )
        if not match:
            raise ValueError(f"Date not found in {pdf_path.name}")
        month_str, day, year = match.groups()
        month_num = datetime.strptime(month_str[:3], "%b").month
        return f"{int(day):02d}-{month_num:02d}-{year}"


# Revised index name extraction that handles various filename patterns
def derive_index_name(pdf_path: Path) -> str:
    """Derive the index name from the PDF filename.

    Handles typical patterns like ``cnx100_aug2013.pdf`` → ``CNX 100``
    and also cases without a trailing number (e.g., ``cnxauto_Aug2013.pdf``) → ``CNX AUTO``.
    """
    stem = pdf_path.stem.lower()
    # Try the standard letters+digits pattern first
    m = re.match(r"([a-z]+)(\d+)", stem)
    if m:
        letters, numbers = m.groups()
        return f"{letters.upper()} {numbers}"
    # Fallback: split on underscore or hyphen and take the first part
    # e.g., cnxauto_Aug2013 -> cnxauto
    fallback = re.split(r"[_-]", stem)[0]
    return fallback.upper()

# Helper to normalize column names coming from PDFs
def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename common variations of required columns to the canonical names.

    The PDF extraction may produce headers with newlines (e.g., "Index MCap\n(Rs. Crores)")
    or extra spaces. This function removes all whitespace characters before matching.
    """
    # Mapping of normalized header → canonical header
    col_map = {
        "weightage(%)": "Weightage(%)",
        "weightage": "Weightage(%)",
        "indexmcap(rscrores)": "Index MCap(Rs. Crores)",
        "indexmcap": "Index MCap(Rs. Crores)",
    }
    new_names = {}
    for col in df.columns:
        # Remove all whitespace and dots, then lower‑case
        key = re.sub(r"[\s\.]+", "", col).lower()
        if key in col_map:
            new_names[col] = col_map[key]
        else:
            new_names[col] = col
    return df.rename(columns=new_names)



def extract_table(pdf_path: Path) -> pd.DataFrame:
    """Extract tables from the PDF using pdfplumber, falling back to camelot."""
    try:
        # Try pdfplumber first
        with pdfplumber.open(pdf_path) as pdf:
            tables = []
            for page in pdf.pages:
                tbl = page.extract_table()
                if tbl:
                    df_page = pd.DataFrame(tbl[1:], columns=tbl[0])
                    tables.append(df_page)
            if tables:
                return pd.concat(tables, ignore_index=True)

        # Fallback to Camelot (import lazily)
        try:
            import camelot
            tables = camelot.read_pdf(str(pdf_path), pages="all", flavor="stream")
            if len(tables) > 0:
                return pd.concat([t.df for t in tables], ignore_index=True)
        except Exception as cam_exc:
            logging.warning(f"Camelot extraction failed for {pdf_path.name}: {cam_exc}")
        raise ValueError(f"No tables found in {pdf_path.name}")
    except Exception as exc:
        logging.error(f"Error extracting table from {pdf_path.name}: {exc}")
        return pd.DataFrame()


def process_pdf(pdf_path: Path) -> pd.DataFrame:
    """Create the final DataFrame for a single PDF.

    Adds ``Date`` and ``Index Name`` columns, normalizes column names,
    merges split columns (e.g., "Index MCap" + "(Rs. Crores)"), fills any
    missing required columns with NaN, and re‑orders columns.
    """
    df = extract_table(pdf_path)
    # Normalise column names (different spellings/casing)
    df = _standardize_columns(df)

    # ----- Merge split columns if they exist -----
    # Index MCap may be split into two separate columns
    if "Index MCap" in df.columns and "(Rs. Crores)" in df.columns:
        df["Index MCap(Rs. Crores)"] = (
            df["Index MCap"].astype(str).replace("nan", "") +
            df["(Rs. Crores)"].astype(str).replace("nan", "")
        ).replace("", pd.NA)
        df = df.drop(columns=["Index MCap", "(Rs. Crores)"])
    # Handle case where Index MCap is split into three parts
    elif "Index MCap" in df.columns and "(Rs." in df.columns and "Crores)" in df.columns:
        df["Index MCap(Rs. Crores)"] = (
            df["Index MCap"].astype(str).replace("nan", "") +
            df["(Rs."].astype(str).replace("nan", "") +
            df["Crores)"].astype(str).replace("nan", "")
        ).replace("", pd.NA)
        df = df.drop(columns=["Index MCap", "(Rs.", "Crores)"])
    # Weightage may be split similarly
    if "Weightage" in df.columns and "(%)" in df.columns:
        df["Weightage(%)"] = (
            df["Weightage"].astype(str).replace("nan", "") +
            df["(%)"].astype(str).replace("nan", "")
        ).replace("", pd.NA)
        df = df.drop(columns=["Weightage", "(%)"])
    # Handle case where Weightage split into two separate words
    elif "Weightage" in df.columns and "%" in df.columns:
        df["Weightage(%)"] = (
            df["Weightage"].astype(str).replace("nan", "") +
            df["%"].astype(str).replace("nan", "")
        ).replace("", pd.NA)
        df = df.drop(columns=["Weightage", "%"])
    # --------------------------------------------

    df["Date"] = extract_date_from_pdf(pdf_path)
    df["Index Name"] = derive_index_name(pdf_path)

    desired_order = [
        "Date",
        "Index Name",
        "Symbol",
        "Security Name",
        "Industry",
        "Close Price",
        "Index MCap(Rs. Crores)",
        "Weightage(%)",
    ]
    # Additional handling for columns that may be split or misnamed
    # Identify any column that contains 'MCap' but is not the canonical name
    mcap_candidates = [col for col in df.columns if 'MCap' in col and col != 'Index MCap(Rs. Crores)']
    if mcap_candidates:
        # Prefer the first candidate and rename it to the canonical name if that column is empty
        cand = mcap_candidates[0]
        if df['Index MCap(Rs. Crores)'].isna().all():
            df.rename(columns={cand: 'Index MCap(Rs. Crores)'}, inplace=True)
    # Similar handling for Weightage column
    weightage_candidates = [col for col in df.columns if 'Weightage' in col and col != 'Weightage(%)']
    if weightage_candidates:
        cand_w = weightage_candidates[0]
        if df['Weightage(%)'].isna().all():
            df.rename(columns={cand_w: 'Weightage(%)'}, inplace=True)
    for col in desired_order:
        if col not in df.columns:
            df[col] = pd.NA
    # Convert market cap and weightage columns to numeric (remove commas)
    if "Index MCap(Rs. Crores)" in df.columns:
        df["Index MCap(Rs. Crores)"] = pd.to_numeric(
            df["Index MCap(Rs. Crores)"].astype(str).str.replace(",", ""), errors="coerce"
        )
    if "Weightage(%)" in df.columns:
        df["Weightage(%)"] = pd.to_numeric(
            df["Weightage(%)"].astype(str).str.replace(",", ""), errors="coerce"
        )
    # Re‑order columns exactly as required
    return df[desired_order]

# ---------------------------------------------------------------
# Main script
# ---------------------------------------------------------------

def main(folder: str) -> None:
    folder_path = Path(folder)
    if not folder_path.is_dir():
        raise NotADirectoryError(f"{folder!r} is not a valid directory")

    logging.info(f"Scanning folder: {folder_path}")
    for pdf_file in sorted(folder_path.glob("*.pdf")):
        try:
            logging.info(f"Processing {pdf_file.name} …")
            df = process_pdf(pdf_file)
            # Ensure output directory exists
            output_dir = folder_path / "csv"
            output_dir.mkdir(parents=True, exist_ok=True)
            out_csv = output_dir / f"{pdf_file.stem}.csv"
            df.to_csv(out_csv, index=False, encoding='utf-8')
            logging.info(f"Saved CSV to {out_csv}")
        except KeyboardInterrupt:
            logging.warning(f"Interrupted while processing {pdf_file.name}; skipping.")
            continue
        except Exception as exc:
            logging.error(f"Failed to process {pdf_file.name}: {exc}")
            continue

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Convert index PDFs to CSV with added Date and Index Name columns"
    )
    parser.add_argument(
        "--folder",
        required=True,
        help="Path to the folder containing the PDF files",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    main(args.folder)
