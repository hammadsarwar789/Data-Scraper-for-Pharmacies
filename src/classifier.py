import re
from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple
from src.config import (
    SERVICE_TAXONOMY,
    EVIDENCE_TYPE_SERVICE,
    EVIDENCE_TYPE_TREATMENT,
    EVIDENCE_TYPE_PRODUCT,
    EVIDENCE_TYPE_CONDITION,
    EVIDENCE_TYPE_BRAND,
)


def build_word_boundary_pattern(terms: List[str]) -> re.Pattern:
    """Builds compiled word-boundary regex pattern for a list of terms."""
    escaped = [re.escape(t.strip()) for t in sorted(terms, key=len, reverse=True) if t.strip()]
    if not escaped:
        return re.compile(r"$^")  # Matches nothing
    pattern_str = r"\b(" + "|".join(escaped) + r")\b"
    return re.compile(pattern_str, re.IGNORECASE)


# Precompile categorized regexes for performance
COMPILED_TAXONOMY: Dict[str, Dict[str, re.Pattern]] = {}
for category, sub_dicts in SERVICE_TAXONOMY.items():
    COMPILED_TAXONOMY[category] = {}
    for ev_type, term_list in sub_dicts.items():
        COMPILED_TAXONOMY[category][ev_type] = build_word_boundary_pattern(term_list)


@dataclass
class ServiceDetectionResult:
    has_botox: bool = False
    has_dermal_fillers: bool = False
    has_skin_aesthetics: bool = False
    has_skin_conditions: bool = False
    has_hair_loss: bool = False
    has_weight_management: bool = False
    has_body_contouring: bool = False

    matched_terms: Set[str] = field(default_factory=set)
    evidence_types: Set[str] = field(default_factory=set)  # {SERVICE, PRODUCT, etc.}
    category_matches: Dict[str, List[Tuple[str, str]]] = field(default_factory=dict)  # cat -> [(term, type)]
    evidence_snippet: str = ""

    @property
    def has_any_treatment(self) -> bool:
        return (
            self.has_botox
            or self.has_dermal_fillers
            or self.has_skin_aesthetics
            or self.has_skin_conditions
            or self.has_hair_loss
            or self.has_weight_management
            or self.has_body_contouring
        )

    @property
    def has_service_or_treatment(self) -> bool:
        """Returns True if there is at least one active SERVICE or TREATMENT mention (not just a standalone product/condition)."""
        return bool(self.evidence_types.intersection({EVIDENCE_TYPE_SERVICE, EVIDENCE_TYPE_TREATMENT}))


def detect_services_in_text(text: str) -> ServiceDetectionResult:
    """Scans text across the full taxonomy and classifies evidence by category and evidence type."""
    if not text:
        return ServiceDetectionResult()

    result = ServiceDetectionResult()
    text_clean = " ".join(text.split())

    type_mapping = {
        "services": EVIDENCE_TYPE_SERVICE,
        "treatments": EVIDENCE_TYPE_TREATMENT,
        "products": EVIDENCE_TYPE_PRODUCT,
        "conditions": EVIDENCE_TYPE_CONDITION,
        "brands": EVIDENCE_TYPE_BRAND,
    }

    for category, type_dict in COMPILED_TAXONOMY.items():
        cat_matches = []
        for sub_type, pattern in type_dict.items():
            matches = pattern.findall(text_clean)
            if matches:
                ev_type = type_mapping.get(sub_type, sub_type.upper())
                result.evidence_types.add(ev_type)
                for m in matches:
                    term_lower = m.lower()
                    result.matched_terms.add(term_lower)
                    cat_matches.append((term_lower, ev_type))

        if cat_matches:
            result.category_matches[category] = cat_matches
            if category == "botox":
                result.has_botox = True
            elif category == "dermal_fillers":
                result.has_dermal_fillers = True
            elif category == "skin_aesthetics":
                result.has_skin_aesthetics = True
            elif category == "skin_conditions":
                result.has_skin_conditions = True
            elif category == "hair_loss":
                result.has_hair_loss = True
            elif category == "weight_management":
                result.has_weight_management = True
            elif category == "body_contouring":
                result.has_body_contouring = True

    if result.has_any_treatment:
        result.evidence_snippet = text_clean[:300]

    return result
