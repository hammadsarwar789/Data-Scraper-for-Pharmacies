from dataclasses import dataclass
from urllib.parse import urlparse
from typing import Dict, List, Any
from rapidfuzz import fuzz

from src.config import DIRECTORY_DOMAINS, WEIGHTS
from src.utils import normalize_postcode, sanitize_pharmacy_name


@dataclass
class IdentityMatchResult:
    name_similarity: float
    is_exact_name: bool
    is_similar_name: bool
    postcode_match_type: str  # "EXACT", "PARTIAL", "NONE"
    town_matched: bool
    is_official_domain: bool
    is_directory_domain: bool
    domain: str
    identity_score: int
    best_matching_item: Dict[str, Any]


def extract_domain(url: str) -> str:
    """Extracts base domain from URL (e.g. https://www.abcpharmacy.co.uk/services -> abcpharmacy.co.uk)."""
    if not url:
        return ""
    try:
        parsed = urlparse(url)
        netloc = parsed.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        return netloc
    except Exception:
        return ""


def is_directory(domain: str) -> bool:
    """Checks if domain is a known third-party directory or social platform."""
    if not domain:
        return False
    return any(dir_domain in domain for dir_domain in DIRECTORY_DOMAINS)


def verify_identity(
    trading_name: str,
    postcode: str,
    town: str,
    search_results: List[Dict[str, Any]]
) -> IdentityMatchResult:
    """Evaluates search results against pharmacy identity (name, postcode, location, domain)."""
    sanitized_target_name = sanitize_pharmacy_name(trading_name).lower()
    norm_target_postcode = normalize_postcode(postcode)
    outward_code = norm_target_postcode[:4] if len(norm_target_postcode) >= 5 else norm_target_postcode
    town_clean = town.lower().strip() if town else ""

    best_name_sim = 0.0
    best_postcode_type = "NONE"
    best_town_matched = False
    best_is_official = False
    best_is_directory = False
    best_domain = ""
    best_item: Dict[str, Any] = {}

    for item in search_results:
        title = item.get("title", "")
        snippet = item.get("snippet", "")
        url = item.get("link", "") or item.get("url", "")
        blob = f"{title} {snippet}".lower()
        blob_norm_postcodes = "".join(blob.split())
        domain = extract_domain(url)

        # 1. Name Matching with RapidFuzz
        clean_title = sanitize_pharmacy_name(title).lower()
        token_sort_score = fuzz.token_sort_ratio(sanitized_target_name, clean_title)
        partial_score = fuzz.partial_ratio(sanitized_target_name, blob)
        effective_name_score = max(token_sort_score, partial_score * 0.9)

        if effective_name_score > best_name_sim:
            best_name_sim = effective_name_score
            best_item = item
            best_domain = domain

        # 2. Postcode Matching
        has_exact_pc = (norm_target_postcode and norm_target_postcode in blob_norm_postcodes) or (postcode.lower() in blob)
        if has_exact_pc:
            best_postcode_type = "EXACT"
        elif best_postcode_type != "EXACT" and outward_code and outward_code in blob_norm_postcodes:
            best_postcode_type = "PARTIAL"

        # 3. Town Matching
        if town_clean and len(town_clean) > 2 and town_clean in blob:
            best_town_matched = True

        # 4. Domain Check
        if domain:
            if is_directory(domain):
                best_is_directory = True
            else:
                name_words = [w for w in sanitized_target_name.split() if len(w) > 3]
                if any(w in domain for w in name_words):
                    best_is_official = True

    is_exact = best_name_sim >= 85.0
    is_similar = best_name_sim >= 55.0

    # Calculate dedicated Identity Score
    id_score = 0
    if is_exact:
        id_score += WEIGHTS["EXACT_NAME_MATCH"]
    elif is_similar:
        id_score += WEIGHTS["SIMILAR_NAME_MATCH"]

    if best_postcode_type == "EXACT":
        id_score += WEIGHTS["EXACT_POSTCODE_MATCH"]
    elif best_postcode_type == "PARTIAL":
        id_score += WEIGHTS["PARTIAL_POSTCODE_MATCH"]

    if best_town_matched:
        id_score += WEIGHTS["TOWN_MATCH"]

    if best_is_official:
        id_score += WEIGHTS["OFFICIAL_DOMAIN"]

    if best_is_directory:
        id_score += WEIGHTS["DIRECTORY_PENALTY"]

    id_score = max(0, min(100, id_score))

    return IdentityMatchResult(
        name_similarity=best_name_sim,
        is_exact_name=is_exact,
        is_similar_name=is_similar,
        postcode_match_type=best_postcode_type,
        town_matched=best_town_matched,
        is_official_domain=best_is_official,
        is_directory_domain=best_is_directory,
        domain=best_domain,
        identity_score=id_score,
        best_matching_item=best_item,
    )
