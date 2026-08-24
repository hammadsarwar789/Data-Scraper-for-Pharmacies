import re
from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple, Any
from src.config import (
    TAXONOMY,
    STATUS_TIER_1_SUPPLIER,
    STATUS_TIER_2_CLINIC,
    STATUS_TIER_3_PRIVATE,
    STATUS_DISCARD_CHAIN,
    STATUS_NO_TARGET,
)

# =====================================================================
# 1. CHAIN & HIGH-STREET BLACKLIST (Instant Discard)
# =====================================================================
KNOWN_COMMUNITY_CHAINS = [
    "boots",
    "well",
    "well pharmacy",
    "superdrug",
    "day lewis",
    "rowlands",
    "rowland",
    "lloyds",
    "lloydspharmacy",
    "asda",
    "asda pharmacy",
    "tesco",
    "tesco pharmacy",
    "tesco instore",
    "morrisons",
    "morrisons pharmacy",
    "sainsbury",
    "sainsburys",
    "cohens",
    "cohens chemist",
    "jhoots",
    "jhoots pharmacy",
    "peak pharmacy",
    "jardines",
    "jardines pharmacy",
    "britannia pharmacy",
    "badham",
    "badham pharmacy",
    "kamsons",
    "kamsons pharmacy",
    "paydens",
    "paydens ltd",
    "avicenna",
    "gordons",
    "gordons chemists",
    "whitworth",
    "whitworth chemists",
    "wymeswold",
    "manor pharmacy",
    "right medicine pharmacy",
    "norchem",
    "dudley taylor",
]

CHAIN_REGEX = re.compile(
    r"\b(" + "|".join([re.escape(c) for c in KNOWN_COMMUNITY_CHAINS]) + r")\b",
    re.IGNORECASE,
)

# =====================================================================
# 2. COMPILED EXPANDED TAXONOMY PATTERNS
# =====================================================================
def compile_regex_list(patterns: List[str]) -> re.Pattern:
    pattern_str = r"\b(" + "|".join(patterns) + r")\b"
    return re.compile(pattern_str, re.IGNORECASE)

AESTHETICS_PATTERN = compile_regex_list(TAXONOMY["aesthetics_botox"])
DERMATOLOGY_PATTERN = compile_regex_list(TAXONOMY["dermatology_skin"])
WEIGHT_LOSS_PATTERN = compile_regex_list(TAXONOMY["weight_loss_lifestyle"])
PRIVATE_RX_PATTERN = compile_regex_list(TAXONOMY["private_prescriptions"])
WHOLESALE_PATTERN = compile_regex_list(TAXONOMY["wholesale_b2b"])


@dataclass
class StrictICPResult:
    is_chain_blacklisted: bool = False
    matched_chain_name: str = ""
    is_qualified_icp: bool = False
    icp_tier: str = "NO_TARGET"  # "TIER_1_SUPPLIER", "TIER_2_CLINIC", "TIER_3_PRIVATE", "NO_TARGET"
    has_aesthetics: bool = False
    has_dermatology: bool = False
    has_weight_loss: bool = False
    has_private_prescriptions: bool = False
    has_wholesale_b2b: bool = False
    matched_aesthetics: List[str] = field(default_factory=list)
    matched_dermatology: List[str] = field(default_factory=list)
    matched_weight_loss: List[str] = field(default_factory=list)
    matched_private_prescriptions: List[str] = field(default_factory=list)
    matched_wholesale_b2b: List[str] = field(default_factory=list)
    evidence_snippet: str = ""
    qualification_reason: str = ""


def check_chain_blacklist(trading_name: str, owner_name: str = "") -> Tuple[bool, str]:
    """Checks if pharmacy belongs to an ordinary retail/community pharmacy chain."""
    for text in [trading_name, owner_name]:
        if not text:
            continue
        m = CHAIN_REGEX.search(text)
        if m:
            return True, m.group().title()
    return False, ""


def evaluate_strict_icp(
    trading_name: str,
    owner_name: str,
    search_snippets: str,
    page_text: str = ""
) -> StrictICPResult:
    """Evaluates whether a pharmacy matches the expanded Private Prescription & Aesthetic ICP tiers.

    Tiers:
    - Tier 1: Aesthetic & B2B Hub (Verified aesthetics/dermatology + Wholesale/Prescriber portal)
    - Tier 2: Aesthetic, Derma & Private Clinic (Verified Botox, fillers, dermatology, or weight loss programs)
    - Tier 3: General Private Prescription Dispensary (Offers private prescribing/clinics but no advanced injectables)
    - Discarded: Chains / Pure Institutional
    - Standard: No private / aesthetic signals detected
    """
    result = StrictICPResult()

    # 1. Gate 1: Check Chain Blacklist
    is_chain, chain_name = check_chain_blacklist(trading_name, owner_name)
    if is_chain:
        result.is_chain_blacklisted = True
        result.matched_chain_name = chain_name
        result.icp_tier = "DISCARD_CHAIN"
        result.qualification_reason = f"Discarded: Major High-Street / Community Chain ({chain_name})"
        return result

    # 2. Combine searchable evidence text
    combined = f"{trading_name} {search_snippets} {page_text}".lower()

    # 3. Match across all expanded categories
    aesthetics_raw = list(set(AESTHETICS_PATTERN.findall(combined)))
    derma_raw = list(set(DERMATOLOGY_PATTERN.findall(combined)))
    weight_raw = list(set(WEIGHT_LOSS_PATTERN.findall(combined)))
    private_rx_raw = list(set(PRIVATE_RX_PATTERN.findall(combined)))
    wholesale_raw = list(set(WHOLESALE_PATTERN.findall(combined)))

    def clean_match_items(raw_items):
        cleaned = set()
        for item in raw_items:
            if isinstance(item, tuple):
                for sub in item:
                    if sub and len(sub.strip()) > 2:
                        cleaned.add(sub.strip())
            elif isinstance(item, str) and len(item.strip()) > 2:
                cleaned.add(item.strip())
        return sorted(list(cleaned))

    matched_aesthetics = clean_match_items(aesthetics_raw)
    matched_derma = clean_match_items(derma_raw)
    matched_weight = clean_match_items(weight_raw)
    matched_private_rx = clean_match_items(private_rx_raw)
    matched_wholesale = clean_match_items(wholesale_raw)

    result.matched_aesthetics = matched_aesthetics
    result.matched_dermatology = matched_derma
    result.matched_weight_loss = matched_weight
    result.matched_private_prescriptions = matched_private_rx
    result.matched_wholesale_b2b = matched_wholesale

    result.has_aesthetics = len(matched_aesthetics) > 0
    result.has_dermatology = len(matched_derma) > 0
    result.has_weight_loss = len(matched_weight) > 0
    result.has_private_prescriptions = len(matched_private_rx) > 0
    result.has_wholesale_b2b = len(matched_wholesale) > 0

    has_any_signal = (
        result.has_aesthetics
        or result.has_dermatology
        or result.has_weight_loss
        or result.has_private_prescriptions
        or result.has_wholesale_b2b
    )

    if has_any_signal:
        result.evidence_snippet = " ".join([search_snippets, page_text])[:350].strip()

    # 4. Qualification Decision Matrix
    # Tier 1 (Gold ICP): Aesthetic & B2B Hub (Aesthetics / Derma + Wholesale / Prescriber portal)
    if (result.has_aesthetics or result.has_dermatology) and result.has_wholesale_b2b:
        result.is_qualified_icp = True
        result.icp_tier = "TIER_1_SUPPLIER"
        details = ", ".join((matched_aesthetics + matched_derma)[:2])
        supply_details = ", ".join(matched_wholesale[:2])
        result.qualification_reason = (
            f"Tier 1 Aesthetic & B2B Hub: Stocks {details} with B2B Wholesale/Supply signals ({supply_details})"
        )

    # Tier 2 (Silver ICP): Aesthetic, Derma & Private Clinic (Botox, Fillers, Derma, or Medical Weight Loss)
    elif result.has_aesthetics or result.has_dermatology or result.has_weight_loss:
        result.is_qualified_icp = True
        result.icp_tier = "TIER_2_CLINIC"
        items = matched_aesthetics + matched_derma + matched_weight
        result.qualification_reason = (
            f"Tier 2 Aesthetic & Derma Clinic: Verified services ({', '.join(items[:3])})"
        )

    # Tier 3 (Bronze ICP): General Private Prescription Dispensary (Private prescribing/clinics)
    elif result.has_private_prescriptions or result.has_wholesale_b2b:
        result.is_qualified_icp = True
        result.icp_tier = "TIER_3_PRIVATE"
        rx_items = matched_private_rx + matched_wholesale
        result.qualification_reason = (
            f"Tier 3 General Private Prescribing: Verified private services ({', '.join(rx_items[:3])})"
        )

    # Standard Community (No ICP)
    else:
        result.is_qualified_icp = False
        result.icp_tier = "NO_TARGET"
        result.qualification_reason = "Standard community dispensing pharmacy (no private/aesthetic signals)"

    return result
