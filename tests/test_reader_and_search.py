import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.excel_reader import load_and_preprocess_pharmacies
from src.search import SearchEngine
from src.config import DATA_DIR


def test_excel_reader_synthetic():
    input_dir = DATA_DIR / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    sample_file = input_dir / "Test_Registered_Premises.xlsx"

    # Simulate GPhC Excel format with 4 header rows before actual table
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
    print("[PASS] Synthetic Excel reader test passed")


def test_ddgs_live_search():
    searcher = SearchEngine(provider="ddgs")
    query = searcher.build_query("Boots Pharmacy", "SW1A1AA", "London")
    results = searcher.query(query, num_results=2)
    assert isinstance(results, list)
    print(f"[PASS] DDGS search engine test passed (Retrieved {len(results)} results)")


if __name__ == "__main__":
    test_excel_reader_synthetic()
    test_ddgs_live_search()
    print("--- Reader and Searcher Tests Passed! ---")
