import re
from dataclasses import dataclass
from typing import Dict, Any

# NHS / Institutional Status Constants
NHS_STATUS_NHS = "INSTITUTIONAL"
NHS_STATUS_NON_NHS = "COMMUNITY_ELIGIBLE"
NHS_STATUS_UNKNOWN = "COMMUNITY_ELIGIBLE"

# Confirmed Pure Institutional Premises Types in GPhC dataset
INSTITUTIONAL_PREMISES_TYPES = {"hospital", "prison"}

# Strict Institutional keywords in Trading Name or Owner Name (internal, non-commercial facilities)
INSTITUTIONAL_NAME_PATTERNS = re.compile(
    r"\b("
    r"hmp |"
    r"h\.m\.p|"
    r"prison|"
    r"her majesty's prison|"
    r"his majesty's prison|"
    r"inpatient pharmacy|"
    r"hospital trust internal dispensary"
    r")\b",
    re.IGNORECASE,
)


@dataclass
class NHSFilterResult:
    status: str  # "INSTITUTIONAL", "COMMUNITY_ELIGIBLE"
    is_nhs: bool
    evidence: str
    reason: str


def evaluate_nhs_status(row: Dict[str, Any]) -> NHSFilterResult:
    """Evaluates whether a pharmacy record is a pure institutional facility (Prison, Internal Hospital Dispensary)

    Community pharmacies holding NHS dispensing contracts or operating inside GP/medical centres
    are kept as ELIGIBLE candidates so they can be qualified for private prescriptions,
    dermatology, aesthetics, weight management, and B2B services.
    """
    trading_name = str(row.get("Trading Name", "")).strip()
    owner_name = str(row.get("Owner Name", "")).strip()
    premises_type = str(row.get("Premises Type", "")).strip().lower()
    address = " ".join([
        str(row.get("Address", "")),
        str(row.get("Address Line 1", "")),
        str(row.get("Address Line 2", "")),
    ]).lower()

    # Rule 1: Strict Statutory Institutional Premises Type in GPhC Dataset (Hospital, Prison)
    if premises_type in INSTITUTIONAL_PREMISES_TYPES:
        return NHSFilterResult(
            status=NHS_STATUS_NHS,
            is_nhs=True,
            evidence=f"Premises Type: '{premises_type.title()}'",
            reason="Hospital or Prison internal statutory institutional premises",
        )

    # Rule 2: Prison / HMP in Name or Owner
    for name_text, source_label in [(trading_name, "Trading Name"), (owner_name, "Owner Name"), (address, "Address")]:
        if name_text:
            match = INSTITUTIONAL_NAME_PATTERNS.search(name_text)
            if match:
                return NHSFilterResult(
                    status=NHS_STATUS_NHS,
                    is_nhs=True,
                    evidence=f"{source_label} contains '{match.group()}' ({name_text})",
                    reason="Internal Institutional / Prison Facility",
                )

    # All standard community pharmacies, health centre pharmacies, and GP surgery pharmacies
    # are eligible to offer private clinics, aesthetics, and cash services.
    return NHSFilterResult(
        status=NHS_STATUS_NON_NHS,
        is_nhs=False,
        evidence="Community Pharmacy (Eligible for private clinics & aesthetics search)",
        reason="Community Pharmacy Candidate",
    )
