import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.identity import IdentityMatchResult
from src.classifier import detect_services_in_text
from src.scorer import calculate_confidence_score
from src.config import STATUS_VERIFIED, STATUS_POSSIBLE, STATUS_REJECTED


def test_verified_aesthetic_clinic():
    # Good identity match + solid service evidence
    identity = IdentityMatchResult(
        name_similarity=95.0,
        is_exact_name=True,
        is_similar_name=True,
        postcode_match_type="EXACT",
        town_matched=True,
        is_official_domain=True,
        is_directory_domain=False,
        domain="abcpharmacy.co.uk",
        identity_score=95,
        best_matching_item={},
    )
    services = detect_services_in_text("Offering expert Botox injections and dermal fillers in our Leeds clinic.")
    score_res = calculate_confidence_score(identity, services, is_website_verified=False)

    assert score_res.total_score >= 80
    assert score_res.confidence_level == "HIGH"
    assert score_res.classification == STATUS_VERIFIED
    assert score_res.identity_gate_passed is True
    print(f"[PASS] test_verified_aesthetic_clinic (Score: {score_res.total_score}, Level: {score_res.confidence_level})")


def test_identity_gate_rejection():
    # Strong treatment keywords but NO identity match (wrong company)
    identity_fail = IdentityMatchResult(
        name_similarity=20.0,
        is_exact_name=False,
        is_similar_name=False,
        postcode_match_type="NONE",
        town_matched=False,
        is_official_domain=False,
        is_directory_domain=False,
        domain="unrelatedaesthetics.co.uk",
        identity_score=0,
        best_matching_item={},
    )
    services = detect_services_in_text("Botox, dermal fillers, Profhilo and lip fillers available.")
    score_res = calculate_confidence_score(identity_fail, services)

    # Identity gate must reject HIGH classification
    assert score_res.classification != STATUS_VERIFIED
    assert score_res.identity_gate_passed is False
    print(f"[PASS] test_identity_gate_rejection (Identity Gate blocked false positive)")


def test_possible_candidate():
    # Moderate identity match (e.g. similar name on third-party directory)
    identity = IdentityMatchResult(
        name_similarity=65.0,
        is_exact_name=False,
        is_similar_name=True,
        postcode_match_type="PARTIAL",
        town_matched=True,
        is_official_domain=False,
        is_directory_domain=True,
        domain="yell.com",
        identity_score=40,
        best_matching_item={},
    )
    services = detect_services_in_text("Provides skincare and aesthetic consultations.")
    score_res = calculate_confidence_score(identity, services)

    assert score_res.classification in (STATUS_POSSIBLE, STATUS_REJECTED)
    print(f"[PASS] test_possible_candidate (Classification: {score_res.classification})")


if __name__ == "__main__":
    print("\n--- Running Scorer Tests ---")
    test_verified_aesthetic_clinic()
    test_identity_gate_rejection()
    test_possible_candidate()
    print("--- All Scorer Tests Passed! ---\n")
