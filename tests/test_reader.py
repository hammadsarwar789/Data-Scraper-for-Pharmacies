import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.utils import normalize_postcode, sanitize_pharmacy_name
from src.excel_reader import load_and_preprocess_pharmacies
from src.config import DATA_DIR


def test_postcode_normalization():
    assert normalize_postcode("SW1A 1AA") == "SW1A1AA"
    assert normalize_postcode("  m1 1aa  ") == "M11AA"
    assert normalize_postcode("ls12ab") == "LS12AB"
    assert normalize_postcode("") == ""
    print("[PASS] test_postcode_normalization")


def test_name_sanitization():
    assert sanitize_pharmacy_name("Boots UK Limited") == "Boots UK"
    assert sanitize_pharmacy_name("ABC Pharmacy Ltd.") == "ABC Pharmacy"
    assert sanitize_pharmacy_name("Care Chemist PLC") == "Care Chemist"
    print("[PASS] test_name_sanitization")


def test_excel_reader_synthetic():
    input_dir = DATA_DIR / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    sample_file = input_dir / "Test_Registered_Premises.xlsx"

    data = [
        ["General Pharmaceutical Council Registered Premises List", "", "", "", ""],
        ["Extracted on 30-06-2026", "", "", "", ""],
        ["Confidential / Official", "", "", "", ""],
        ["", "", "", "", ""],
        ["Registration Number", "Trading Name", "Address", "Town", "Postcode"],
        ["1034567", "Acme Aesthetics & Pharmacy", "12 High St", "London", "W1A 1AA"],
        ["1034568", "Boots UK", "45 Market Pl", "Manchester", "M1 1AA"],
        ["1034569", "Care Chemist", "99 Station Rd", "Leeds", "LS1 2AB"],
    ]

    df_synth = pd.DataFrame(data)
    df_synth.to_excel(sample_file, index=False, header=False)

    df_loaded, path_used = load_and_preprocess_pharmacies(str(sample_file))

    assert len(df_loaded) == 3
    assert "pharmacy_id" in df_loaded.columns
    assert "Normalized_Postcode" in df_loaded.columns
    assert df_loaded.iloc[0]["Normalized_Postcode"] == "W1A1AA"
    print("[PASS] test_excel_reader_synthetic")


if __name__ == "__main__":
    print("\n--- Running Reader Tests ---")
    test_postcode_normalization()
    test_name_sanitization()
    test_excel_reader_synthetic()
    print("--- All Reader Tests Passed! ---\n")
