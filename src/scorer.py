from dataclasses import dataclass, field
from typing import Dict
from src.config import (
    WEIGHTS,
    THRESHOLDS,
    IDENTITY_GATE_MINIMUM_SCORE,
    STATUS_VERIFIED,
    STATUS_POSSIBLE,
    STATUS_REJECTED,
    EVIDENCE_TYPE_SERVICE,
    EVIDENCE_TYPE_TREATMENT,
    EVIDENCE_TYPE_PRODUCT,
    EVIDENCE_TYPE_CONDITION,
    EVIDENCE_TYPE_BRAND,
)
from src.identity import IdentityMatchResult
from src.classifier import ServiceDetectionResult


@dataclass
class ScoringResult:
    total_score: int
    confidence_level: str  # "HIGH", "MEDIUM", "LOW", "NO_MATCH"
    classification: str    # "VERIFIED", "POSSIBLE", "REJECTED"
    score_breakdown: Dict[str, int] = field(default_factory=dict)
    identity_gate_passed: bool = False


def calculate_confidence_score(
    identity: IdentityMatchResult,
    services: ServiceDetectionResult,
    is_website_verified: bool = False
) -> ScoringResult:
    """Calculates weighted confidence score with strict identity gating and evidence type differentiation."""
    if not services.has_any_treatment:
        return ScoringResult(
            total_score=0,
            confidence_level="NO_MATCH",
            classification=STATUS_REJECTED,
            score_breakdown={"NO_TREATMENT_EVIDENCE": 0},
            identity_gate_passed=False,
        )

    score = 0
    breakdown = {}

    # 1. Identity Scoring
    if identity.is_exact_name:
        score += WEIGHTS["EXACT_NAME_MATCH"]
        breakdown["EXACT_NAME_MATCH"] = WEIGHTS["EXACT_NAME_MATCH"]
    elif identity.is_similar_name:
        score += WEIGHTS["SIMILAR_NAME_MATCH"]
        breakdown["SIMILAR_NAME_MATCH"] = WEIGHTS["SIMILAR_NAME_MATCH"]

    if identity.postcode_match_type == "EXACT":
        score += WEIGHTS["EXACT_POSTCODE_MATCH"]
        breakdown["EXACT_POSTCODE_MATCH"] = WEIGHTS["EXACT_POSTCODE_MATCH"]
    elif identity.postcode_match_type == "PARTIAL":
        score += WEIGHTS["PARTIAL_POSTCODE_MATCH"]
        breakdown["PARTIAL_POSTCODE_MATCH"] = WEIGHTS["PARTIAL_POSTCODE_MATCH"]

    if identity.town_matched:
        score += WEIGHTS["TOWN_MATCH"]
        breakdown["TOWN_MATCH"] = WEIGHTS["TOWN_MATCH"]

    if identity.is_official_domain:
        score += WEIGHTS["OFFICIAL_DOMAIN"]
        breakdown["OFFICIAL_DOMAIN"] = WEIGHTS["OFFICIAL_DOMAIN"]

    if identity.is_directory_domain:
        score += WEIGHTS["DIRECTORY_PENALTY"]
        breakdown["DIRECTORY_PENALTY"] = WEIGHTS["DIRECTORY_PENALTY"]

    # 2. Evidence Type Scoring
    if EVIDENCE_TYPE_SERVICE in services.evidence_types:
        score += WEIGHTS["SERVICE_EVIDENCE"]
        breakdown["SERVICE_EVIDENCE"] = WEIGHTS["SERVICE_EVIDENCE"]
    elif EVIDENCE_TYPE_TREATMENT in services.evidence_types:
        score += WEIGHTS["TREATMENT_EVIDENCE"]
        breakdown["TREATMENT_EVIDENCE"] = WEIGHTS["TREATMENT_EVIDENCE"]
    elif EVIDENCE_TYPE_BRAND in services.evidence_types:
        score += WEIGHTS["BRAND_EVIDENCE"]
        breakdown["BRAND_EVIDENCE"] = WEIGHTS["BRAND_EVIDENCE"]
    elif EVIDENCE_TYPE_CONDITION in services.evidence_types:
        score += WEIGHTS["CONDITION_EVIDENCE"]
        breakdown["CONDITION_EVIDENCE"] = WEIGHTS["CONDITION_EVIDENCE"]
    elif EVIDENCE_TYPE_PRODUCT in services.evidence_types:
        score += WEIGHTS["PRODUCT_EVIDENCE"]
        breakdown["PRODUCT_EVIDENCE"] = WEIGHTS["PRODUCT_EVIDENCE"]

    # 3. Category Priority Scoring
    if services.has_botox:
        score += WEIGHTS["BOTOX_EVIDENCE"]
        breakdown["BOTOX_EVIDENCE"] = WEIGHTS["BOTOX_EVIDENCE"]
    if services.has_dermal_fillers:
        score += WEIGHTS["FILLER_EVIDENCE"]
        breakdown["FILLER_EVIDENCE"] = WEIGHTS["FILLER_EVIDENCE"]
    if services.has_skin_aesthetics:
        score += WEIGHTS["AESTHETIC_EVIDENCE"]
        breakdown["AESTHETIC_EVIDENCE"] = WEIGHTS["AESTHETIC_EVIDENCE"]
    if services.has_skin_conditions:
        score += WEIGHTS["SKIN_CONDITION_EVIDENCE"]
        breakdown["SKIN_CONDITION_EVIDENCE"] = WEIGHTS["SKIN_CONDITION_EVIDENCE"]
    if services.has_hair_loss:
        score += WEIGHTS["HAIR_LOSS_EVIDENCE"]
        breakdown["HAIR_LOSS_EVIDENCE"] = WEIGHTS["HAIR_LOSS_EVIDENCE"]
    if services.has_weight_management:
        score += WEIGHTS["WEIGHT_LOSS_EVIDENCE"]
        breakdown["WEIGHT_LOSS_EVIDENCE"] = WEIGHTS["WEIGHT_LOSS_EVIDENCE"]
    if services.has_body_contouring:
        score += WEIGHTS["BODY_CONTOURING_EVIDENCE"]
        breakdown["BODY_CONTOURING_EVIDENCE"] = WEIGHTS["BODY_CONTOURING_EVIDENCE"]

    # 4. Deep Website Boost
    if is_website_verified:
        score += WEIGHTS["WEBSITE_VERIFIED_BOOST"]
        breakdown["WEBSITE_VERIFIED_BOOST"] = WEIGHTS["WEBSITE_VERIFIED_BOOST"]

    final_score = max(0, min(100, score))

    # 5. Strict Identity Gate Evaluation
    identity_gate_passed = (
        identity.identity_score >= IDENTITY_GATE_MINIMUM_SCORE
        and (identity.is_exact_name or identity.is_similar_name or identity.postcode_match_type == "EXACT")
    )

    # Classification logic with Identity Gate enforcement
    if final_score >= THRESHOLDS["HIGH"] and identity_gate_passed and services.has_service_or_treatment:
        confidence = "HIGH"
        classification = STATUS_VERIFIED
    elif final_score >= THRESHOLDS["MEDIUM"] and (identity_gate_passed or identity.is_similar_name):
        confidence = "MEDIUM"
        classification = STATUS_POSSIBLE
    elif final_score >= THRESHOLDS["LOW"]:
        confidence = "LOW"
        classification = STATUS_REJECTED
    else:
        confidence = "NO_MATCH"
        classification = STATUS_REJECTED

    return ScoringResult(
        total_score=final_score,
        confidence_level=confidence,
        classification=classification,
        score_breakdown=breakdown,
        identity_gate_passed=identity_gate_passed,
    )
