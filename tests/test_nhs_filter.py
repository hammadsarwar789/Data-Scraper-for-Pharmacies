import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.nhs_filter import (
    evaluate_nhs_status,
    NHS_STATUS_NHS,
    NHS_STATUS_NON_NHS,
)


def test_hospital_and_prison_premises():
    row_hospital = {"Premises Type": "Hospital", "Trading Name": "General Dispensary"}
    res1 = evaluate_nhs_status(row_hospital)
    assert res1.is_nhs is True
    assert res1.status == NHS_STATUS_NHS
    assert "Hospital" in res1.evidence

    row_prison = {"Premises Type": "Prison", "Trading Name": "Inmate Pharmacy"}
    res2 = evaluate_nhs_status(row_prison)
    assert res2.is_nhs is True
    assert res2.status == NHS_STATUS_NHS
    print("[PASS] test_hospital_and_prison_premises: Correctly flagged as institutional")


def test_hmp_prison_name():
    row_hmp = {
        "Trading Name": "HMP Wandsworth Dispensary",
        "Owner Name": "Ministry of Justice",
        "Premises Type": "Community",
    }
    res = evaluate_nhs_status(row_hmp)
    assert res.is_nhs is True
    assert res.status == NHS_STATUS_NHS
    print("[PASS] test_hmp_prison_name: Correctly flagged as Prison Facility")


def test_community_pharmacy_with_nhs_contract_is_eligible():
    row_trust = {
        "Trading Name": "St George Community Pharmacy",
        "Owner Name": "St George's Healthcare Ltd",
        "Premises Type": "Community",
    }
    res = evaluate_nhs_status(row_trust)
    assert res.is_nhs is False
    assert res.status == NHS_STATUS_NON_NHS
    print("[PASS] test_community_pharmacy_with_nhs_contract_is_eligible: Allowed to proceed to private/aesthetic search")


def test_private_pharmacy_candidate():
    row_private = {
        "Trading Name": "Kindred Aesthetics & Pharmacy",
        "Owner Name": "Kindred Health Ltd",
        "Premises Type": "Community",
    }
    res = evaluate_nhs_status(row_private)
    assert res.is_nhs is False
    assert res.status == NHS_STATUS_NON_NHS
    print("[PASS] test_private_pharmacy_candidate: Allowed to proceed to aesthetic search")


if __name__ == "__main__":
    print("\n--- Running NHS Pre-Filter Tests ---")
    test_hospital_and_prison_premises()
    test_hmp_prison_name()
    test_community_pharmacy_with_nhs_contract_is_eligible()
    test_private_pharmacy_candidate()
    print("--- All NHS Pre-Filter Tests Passed! ---\n")
