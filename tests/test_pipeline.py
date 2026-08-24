import os
import sys
from pathlib import Path
import pandas as pd

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.utils import normalize_postcode, sanitize_pharmacy_name
from src.classifier import detect_services_in_text
from src.identity import verify_identity
from src.scorer import calculate_confidence_score
from src.exporter import export_results_to_excel
from src.config import DATA_DIR, OUTPUT_DIR


def test_postcode_normalization():
    assert normalize_postcode("SW1A 1AA") == "SW1A1AA"
    assert normalize_postcode("  m1 1aa  ") == "M11AA"
    assert normalize_postcode("") == ""
    print("[PASS] Postcode normalization test passed")


def test_classifier_detection():
    # Test Botox & Anti-Wrinkle
    res1 = detect_services_in_text("We offer expert Botox and anti-wrinkle injections in our Leeds clinic.")
    assert res1.has_botox is True
    assert "botox" in res1.matched_terms or "anti-wrinkle injections" in res1.matched_terms

    # Test Dermal Fillers & Aesthetics
    res2 = detect_services_in_text("Specialist in dermal fillers and aesthetic skin rejuvenation.")
    assert res2.has_dermal_fillers is True
    assert res2.has_skin_aesthetics is True

    # Test Non-matching text
    res3 = detect_services_in_text("Standard community pharmacy offering NHS prescriptions and flu jabs.")
    assert res3.has_any_treatment is False
    print("[PASS] Classifier regex detection test passed")


def test_identity_and_scoring():
    trading_name = "ABC Pharmacy"
    postcode = "LS1 2AB"
    town = "Leeds"

    mock_serp = [
        {
            "title": "ABC Pharmacy Leeds - Aesthetics & Botox Clinic",
            "snippet": "Offering dermal fillers, Botox, and anti-wrinkle treatments at LS1 2AB.",
            "link": "https://abcpharmacy.co.uk/services/aesthetics",
        }
    ]

    identity = verify_identity(trading_name, postcode, town, mock_serp)
    assert identity.is_exact_name is True or identity.is_similar_name is True
    assert identity.postcode_match_type == "EXACT"
    assert identity.town_matched is True
    assert identity.is_official_domain is True

    services = detect_services_in_text(f"{mock_serp[0]['title']} {mock_serp[0]['snippet']}")
    scoring = calculate_confidence_score(identity, services, is_website_verified=False)

    assert scoring.total_score >= 80
    assert scoring.confidence_level == "HIGH"
    assert scoring.classification in ("VERIFIED", "verified")
    print(f"[PASS] Identity and scoring test passed (Score: {scoring.total_score}, Confidence: {scoring.confidence_level})")


def test_excel_export():
    sample_records = [
        {
            "Pharmacy ID": "abc_pharmacy_ls12ab",
            "Trading Name": "ABC Pharmacy",
            "Address": "123 High Street",
            "Town": "Leeds",
            "Postcode": "LS1 2AB",
            "Confidence Score": 95,
            "Confidence Level": "HIGH",
            "Classification": "VERIFIED",
            "Botox Detected": "YES",
            "Anti-Wrinkle Detected": "YES",
            "Dermal Filler Detected": "YES",
            "Aesthetic Services Detected": "YES",
            "Other Treatments Detected": "NO",
            "Matched Keywords": "anti-wrinkle, botox, dermal fillers",
            "Evidence Domain": "abcpharmacy.co.uk",
            "Evidence URL": "https://abcpharmacy.co.uk/services/aesthetics",
            "Evidence Snippet": "Offering dermal fillers, Botox, and anti-wrinkle treatments.",
            "Verification Method": "SERP_SNIPPETS",
            "Status": "COMPLETED",
        },
        {
            "Pharmacy ID": "xyz_chemist_m11aa",
            "Trading Name": "XYZ Chemist",
            "Address": "45 Market St",
            "Town": "Manchester",
            "Postcode": "M1 1AA",
            "Confidence Score": 0,
            "Confidence Level": "NO_MATCH",
            "Classification": "REJECTED",
            "Botox Detected": "NO",
            "Anti-Wrinkle Detected": "NO",
            "Dermal Filler Detected": "NO",
            "Aesthetic Services Detected": "NO",
            "Other Treatments Detected": "NO",
            "Matched Keywords": "",
            "Evidence Domain": "",
            "Evidence URL": "",
            "Evidence Snippet": "No matching treatments.",
            "Verification Method": "SERP_ONLY",
            "Status": "COMPLETED",
        },
    ]

    test_out = OUTPUT_DIR / "Test_Output.xlsx"
    export_results_to_excel(sample_records, test_out)
    assert test_out.exists()
    print(f"[PASS] Excel multi-sheet export test passed: {test_out}")


if __name__ == "__main__":
    print("\n--- Running Pipeline Self-Tests ---")
    test_postcode_normalization()
    test_classifier_detection()
    test_identity_and_scoring()
    test_excel_export()
    print("--- All Unit Tests Successfully Passed! ---\n")
