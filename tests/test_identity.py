import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.identity import verify_identity, extract_domain, is_directory


def test_domain_extraction():
    assert extract_domain("https://www.abcpharmacy.co.uk/services") == "abcpharmacy.co.uk"
    assert extract_domain("http://xyzclinic.com") == "xyzclinic.com"
    assert is_directory("yell.com") is True
    assert is_directory("nhs.uk") is True
    assert is_directory("abcpharmacy.co.uk") is False
    print("[PASS] test_domain_extraction")


def test_identity_matching():
    trading_name = "ABC Pharmacy"
    postcode = "LS1 2AB"
    town = "Leeds"

    # Positive match
    results_good = [
        {
            "title": "ABC Pharmacy Leeds - Aesthetics & Travel Clinic",
            "snippet": "We provide aesthetic consultations at 12 High St, Leeds LS1 2AB.",
            "url": "https://abcpharmacy.co.uk/aesthetics",
        }
    ]
    id_good = verify_identity(trading_name, postcode, town, results_good)
    assert id_good.is_exact_name is True or id_good.is_similar_name is True
    assert id_good.postcode_match_type == "EXACT"
    assert id_good.town_matched is True
    assert id_good.is_official_domain is True
    assert id_good.identity_score >= 70

    # Unrelated entity (different company name)
    results_bad = [
        {
            "title": "Unrelated Beauty Salon",
            "snippet": "Botox and fillers in London SW1A 1AA.",
            "url": "https://randombeauty.co.uk",
        }
    ]
    id_bad = verify_identity(trading_name, postcode, town, results_bad)
    assert id_bad.is_exact_name is False
    assert id_bad.is_similar_name is False
    assert id_bad.identity_score < 30
    print("[PASS] test_identity_matching")


if __name__ == "__main__":
    print("\n--- Running Identity Tests ---")
    test_domain_extraction()
    test_identity_matching()
    print("--- All Identity Tests Passed! ---\n")
