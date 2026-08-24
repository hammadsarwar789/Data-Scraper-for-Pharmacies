import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.classifier import detect_services_in_text
from src.config import (
    EVIDENCE_TYPE_SERVICE,
    EVIDENCE_TYPE_PRODUCT,
    EVIDENCE_TYPE_CONDITION,
    EVIDENCE_TYPE_TREATMENT,
    EVIDENCE_TYPE_BRAND,
)


def test_botox_and_fillers():
    res = detect_services_in_text(
        "Our clinic offers Botox injections, dermal fillers, and Juvederm lip enhancements."
    )
    assert res.has_botox is True
    assert res.has_dermal_fillers is True
    assert "botox injections" in res.matched_terms or "botox" in res.matched_terms
    assert "juvederm" in res.matched_terms
    assert res.has_service_or_treatment is True
    assert EVIDENCE_TYPE_BRAND in res.evidence_types or EVIDENCE_TYPE_SERVICE in res.evidence_types
    print("[PASS] test_botox_and_fillers")


def test_weight_loss_product_vs_service():
    # Only product mention
    res_product = detect_services_in_text("Stockists of Mounjaro and Wegovy prescription items.")
    assert res_product.has_weight_management is True
    assert EVIDENCE_TYPE_PRODUCT in res_product.evidence_types
    assert EVIDENCE_TYPE_SERVICE not in res_product.evidence_types
    assert res_product.has_service_or_treatment is False

    # Full service clinic mention
    res_service = detect_services_in_text("Join our medical weight loss clinic for consultation.")
    assert res_service.has_weight_management is True
    assert EVIDENCE_TYPE_SERVICE in res_service.evidence_types
    assert res_service.has_service_or_treatment is True
    print("[PASS] test_weight_loss_product_vs_service")


def test_hair_loss_and_dermatology():
    res = detect_services_in_text("Specialist hair loss clinic offering PRP hair treatments and acne consultations.")
    assert res.has_hair_loss is True
    assert res.has_skin_conditions is True
    assert res.has_service_or_treatment is True
    print("[PASS] test_hair_loss_and_dermatology")


def test_no_matches():
    res = detect_services_in_text("Boots Community Pharmacy - NHS repeat prescriptions and flu vaccines.")
    assert res.has_any_treatment is False
    print("[PASS] test_no_matches")


if __name__ == "__main__":
    print("\n--- Running Classifier Tests ---")
    test_botox_and_fillers()
    test_weight_loss_product_vs_service()
    test_hair_loss_and_dermatology()
    test_no_matches()
    print("--- All Classifier Tests Passed! ---\n")
