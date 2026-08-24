import os
from pathlib import Path
from typing import Optional, Tuple
import pandas as pd

from src.config import INPUT_DIR, BASE_DIR
from src.utils import clean_text, normalize_postcode, logger


def find_input_file(custom_path: Optional[str] = None) -> Path:
    """Finds the input Excel file in custom path, data/input, or workspace root."""
    if custom_path:
        p = Path(custom_path)
        if p.exists():
            return p
        raise FileNotFoundError(f"Specified input file not found: {custom_path}")

    # Check data/input directory
    excel_files = list(INPUT_DIR.glob("*.xlsx")) + list(INPUT_DIR.glob("*.xls"))
    if excel_files:
        return excel_files[0]

    # Check workspace root
    root_files = list(BASE_DIR.glob("*.xlsx")) + list(BASE_DIR.glob("*.xls"))
    if root_files:
        return root_files[0]

    raise FileNotFoundError(
        f"No Excel (.xlsx / .xls) file found in {INPUT_DIR} or {BASE_DIR}. "
        "Please place your pharmacy dataset in 'data/input/'."
    )


def detect_header_and_read(file_path: Path) -> pd.DataFrame:
    """Reads Excel file by automatically detecting the header row containing 'Trading Name' or 'Postcode'."""
    # Try reading first 15 rows to find header row index
    preview = pd.read_excel(file_path, header=None, nrows=15)
    header_idx = None

    for idx, row in preview.iterrows():
        row_str = " ".join([str(val).lower() for val in row if pd.notna(val)])
        if "trading name" in row_str or ("premises" in row_str and "postcode" in row_str):
            header_idx = idx
            break

    if header_idx is not None:
        logger.info(f"Detected header row at index {header_idx} in {file_path.name}")
        df = pd.read_excel(file_path, skiprows=header_idx)
    else:
        logger.warning(f"Could not auto-detect header row in {file_path.name}, falling back to default header=0")
        df = pd.read_excel(file_path)

    return df


def load_and_preprocess_pharmacies(file_path: Optional[str] = None) -> Tuple[pd.DataFrame, Path]:
    """Loads pharmacy spreadsheet, normalizes columns and postcodes, creates pharmacy_id, and pre-filters."""
    target_file = find_input_file(file_path)
    logger.info(f"Loading pharmacy dataset from {target_file}")

    df_raw = detect_header_and_read(target_file)

    # Normalize column names
    df_raw.columns = [str(c).strip() for c in df_raw.columns]

    # Column mapping helper to handle standard GPhC variations
    col_map = {}
    for col in df_raw.columns:
        col_lower = col.lower()
        if "trading name" in col_lower:
            col_map[col] = "Trading Name"
        elif "postcode" in col_lower:
            col_map[col] = "Postcode"
        elif "town" in col_lower or "city" in col_lower:
            col_map[col] = "Town"
        elif "address" in col_lower and "line" not in col_lower and "address" not in col_map.values():
            col_map[col] = "Address"
        elif "premises type" in col_lower:
            col_map[col] = "Premises Type"
        elif "owner name" in col_lower:
            col_map[col] = "Owner Name"
        elif "registration number" in col_lower or "reg number" in col_lower or "gphc" in col_lower:
            col_map[col] = "Registration Number"

    df = df_raw.rename(columns=col_map).copy()

    # Ensure required columns exist
    if "Trading Name" not in df.columns:
        # If not found by exact mapping, look for any column containing 'name'
        for col in df.columns:
            if "name" in col.lower():
                df.rename(columns={col: "Trading Name"}, inplace=True)
                break

    if "Postcode" not in df.columns:
        for col in df.columns:
            if "postcode" in col.lower() or "postal" in col.lower():
                df.rename(columns={col: "Postcode"}, inplace=True)
                break

    if "Trading Name" not in df.columns or "Postcode" not in df.columns:
        raise ValueError(
            f"Could not locate 'Trading Name' and 'Postcode' columns in {target_file.name}. "
            f"Available columns: {list(df.columns)}"
        )

    # Clean fields
    df["Trading Name"] = df["Trading Name"].apply(clean_text)
    df["Postcode"] = df["Postcode"].apply(clean_text)
    df["Normalized_Postcode"] = df["Postcode"].apply(normalize_postcode)
    
    if "Town" in df.columns:
        df["Town"] = df["Town"].apply(clean_text)
    else:
        df["Town"] = ""

    # Pre-filtering: remove invalid rows without name or postcode
    initial_count = len(df)
    df = df[df["Trading Name"].str.len() > 1].copy()
    df = df[df["Normalized_Postcode"].str.len() >= 4].copy()

    # Generate unique pharmacy_id
    df["pharmacy_id"] = (
        df["Trading Name"].str.lower().str.replace(r"[^\w\s]", "", regex=True).str.replace(r"\s+", "_", regex=True)
        + "_"
        + df["Normalized_Postcode"].str.lower()
    )

    # Deduplicate on pharmacy_id
    df = df.drop_duplicates(subset=["pharmacy_id"]).reset_index(drop=True)
    logger.info(f"Loaded {len(df)} valid records (filtered out {initial_count - len(df)} empty/duplicate rows)")

    return df, target_file
