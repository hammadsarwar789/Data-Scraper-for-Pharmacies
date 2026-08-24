import os
from pathlib import Path
from dotenv import load_dotenv

# Base Directory & Env
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Directories
DATA_DIR = BASE_DIR / "data"
INPUT_DIR = DATA_DIR / "input"
OUTPUT_DIR = DATA_DIR / "output"
CACHE_DIR = BASE_DIR / "cache"
LOGS_DIR = BASE_DIR / "logs"

# Ensure all workspace directories exist
for directory in [INPUT_DIR, OUTPUT_DIR, CACHE_DIR, LOGS_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# Files
SEARCH_CACHE_FILE = CACHE_DIR / "search_results.json"
PROGRESS_STATE_FILE = CACHE_DIR / "progress_state.json"
WEBSITE_CACHE_FILE = CACHE_DIR / "website_cache.json"
LOG_FILE = LOGS_DIR / "processing.log"
DEFAULT_OUTPUT_FILE = OUTPUT_DIR / "Aesthetic_Pharmacies_Verified.xlsx"

# API & Search Config
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "").strip()
DEFAULT_SEARCH_PROVIDER = os.getenv("DEFAULT_SEARCH_PROVIDER", "serper").strip().lower()
SEARCH_CONCURRENCY = int(os.getenv("SEARCH_CONCURRENCY", "3"))
SEARCH_DELAY_SECONDS = float(os.getenv("SEARCH_DELAY_SECONDS", "0.1"))

# Status Constants
STATUS_PENDING = "pending"
STATUS_SEARCHED = "searched"
STATUS_VERIFIED = "verified"
STATUS_POSSIBLE = "possible"
STATUS_REJECTED = "rejected"
STATUS_ERROR = "error"
STATUS_SKIPPED = "skipped"
STATUS_SKIPPED_NHS = "skipped_nhs"
STATUS_NHS_CONFIRMED = "nhs_confirmed"
STATUS_NON_NHS = "non_nhs"
STATUS_NHS_UNCERTAIN = "uncertain"
STATUS_VERIFIED_TARGET = "verified_target"
STATUS_POSSIBLE_TARGET = "possible_target"
STATUS_NO_TARGET = "no_target"
STATUS_TIER_1_SUPPLIER = "tier_1_supplier"
STATUS_TIER_2_CLINIC = "tier_2_clinic"
STATUS_TIER_3_PRIVATE = "tier_3_private"
STATUS_DISCARD_CHAIN = "discard_chain"
STATUS_DISCARD_INSTITUTIONAL = "discard_institutional"
STATUS_DISCARD_COMMUNITY = "discard_community"

# Expanded Regex Taxonomy for Private Prescriptions, Derma, Weight Loss, Aesthetics, and B2B
TAXONOMY = {
    "private_prescriptions": [
        r"private\s+prescription(s)?",
        r"private\s+clinic",
        r"prescribing\s+service",
        r"independent\s+prescriber",
        r"online\s+consultation",
        r"walk-in\s+clinic",
        r"private\s+gp\s+service",
        r"private\s+doctor",
        r"travel\s+clinic",
        r"blood\s+testing\s+clinic",
        r"phlebotomy\s+clinic",
        r"allergy\s+testing",
        r"health\s+screening",
    ],
    "dermatology_skin": [
        r"dermatology",
        r"acne\s+treatment",
        r"pigmentation",
        r"eczema\s+clinic",
        r"rosacea",
        r"chemical\s+peels?",
        r"microneedling",
        r"skin\s+booster(s)?",
        r"profhilo",
        r"polynucleotide(s)?",
        r"plenhyage",
        r"ameela",
        r"nucleofill",
        r"lumi\s+eyes",
        r"seventy\s+hyal",
        r"sunekos",
        r"jalupro",
        r"hydrafacial",
        r"skin\s+rejuvenation",
        r"skin\s+clinic",
    ],
    "weight_loss_lifestyle": [
        r"weight\s+loss(\s+clinic)?",
        r"medical\s+weight\s+management",
        r"wegovy",
        r"mounjaro",
        r"ozempic",
        r"saxenda",
        r"tirzepatide",
        r"semaglutide",
        r"liraglutide",
        r"mysimba",
        r"orlistat",
        r"weight\s+loss\s+injections?",
    ],
    "aesthetics_botox": [
        r"botox(\s+clinic|\s+injections)?",
        r"anti[\s-]wrinkle(\s+injections|\s+treatment)?",
        r"wrinkle\s+relaxing",
        r"dermal\s+fillers?",
        r"lip\s+fillers?",
        r"cheek\s+fillers?",
        r"jawline\s+filler",
        r"tear\s+trough",
        r"juvederm",
        r"restylane",
        r"teosyal",
        r"belotero",
        r"revolax",
        r"sculptra",
        r"radiesse",
        r"ellanse",
        r"azzalure",
        r"bocouture",
        r"dysport",
        r"alluzience",
        r"vistabel",
        r"botulinum\s+toxin",
        r"aqualyx",
        r"lemon\s+bottle",
        r"fat\s+dissolving",
        r"desoface",
        r"desobody",
    ],
    "wholesale_b2b": [
        r"trade\s+account(s)?",
        r"clinic\s+suppl(y|ies)",
        r"practitioner\s+suppl(y|ies)",
        r"practitioner\s+portal",
        r"practitioners\s+only",
        r"aesthetic\s+wholesal(e|er)",
        r"pharmacy\s+wholesale",
        r"prescriber\s+dispensing",
        r"prescriber\s+services",
        r"prescriber\s+ordering",
        r"dispensing\s+for\s+prescribers",
        r"order\s+aesthetics\s+online",
        r"aesthetic\s+distribut(or|ion)",
    ],
}

# Evidence Types
EVIDENCE_TYPE_SERVICE = "SERVICE"
EVIDENCE_TYPE_TREATMENT = "TREATMENT"
EVIDENCE_TYPE_PRODUCT = "PRODUCT"
EVIDENCE_TYPE_CONDITION = "CONDITION"
EVIDENCE_TYPE_BRAND = "BRAND"

# Expanded Categorized Service Taxonomy with Granular Evidence Types
SERVICE_TAXONOMY = {
    "botox": {
        "services": [
            "botox clinic",
            "botox treatment",
            "botox injections",
            "anti-wrinkle clinic",
            "anti-wrinkle treatment",
            "anti-wrinkle injections",
            "anti wrinkle clinic",
            "anti wrinkle treatment",
            "anti wrinkle injections",
            "wrinkle relaxing clinic",
            "wrinkle relaxing treatment",
            "wrinkle relaxing injections",
            "wrinkle treatment",
            "botulinum toxin clinic",
            "botulinum toxin treatment",
            "botulinum toxin injections",
        ],
        "treatments": [
            "botox",
            "anti-wrinkle",
            "anti wrinkle",
            "antiwrinkle",
            "wrinkle relaxing",
            "botulinum toxin",
        ],
        "brands": [
            "azzalure",
            "bocouture",
            "dysport",
            "alluzience",
            "vistabel",
        ],
    },
    "dermal_fillers": {
        "services": [
            "dermal filler clinic",
            "dermal filler treatment",
            "dermal filler injections",
            "lip filler clinic",
            "lip filler treatment",
            "lip filler injections",
            "cheek filler clinic",
            "facial filler clinic",
            "jawline filler treatment",
            "tear trough treatment",
        ],
        "treatments": [
            "dermal filler",
            "dermal fillers",
            "lip filler",
            "lip fillers",
            "cheek filler",
            "cheek fillers",
            "facial filler",
            "facial fillers",
            "chin filler",
            "jawline filler",
            "tear trough filler",
            "tear trough",
            "nasolabial filler",
        ],
        "brands": [
            "juvederm",
            "restylane",
            "teosyal",
            "belotero",
            "revolax",
            "profhilo structura",
            "sculptra",
            "radiesse",
        ],
    },
    "skin_aesthetics": {
        "services": [
            "aesthetic clinic",
            "aesthetics clinic",
            "cosmetic clinic",
            "cosmetics clinic",
            "skin clinic",
            "medical aesthetics",
            "facial aesthetics",
            "skin rejuvenation clinic",
            "aesthetic pharmacy",
            "laser skin clinic",
        ],
        "treatments": [
            "aesthetic",
            "aesthetics",
            "cosmetic treatments",
            "skin rejuvenation",
            "laser skin treatment",
            "ipl",
            "dermaplaning",
            "microdermabrasion",
            "microneedling",
            "micro-needling",
            "chemical peel",
            "chemical peels",
            "hydrafacial",
            "skin booster",
            "skin boosters",
            "polynucleotide",
            "polynucleotides",
            "profhilo",
            "lumi eyes",
            "seventy hyal",
        ],
        "brands": [
            "hydrafacial",
            "profhilo",
            "plenhyage",
            "ameela",
            "nucleofill",
            "dermapen",
        ],
    },
    "skin_conditions": {
        "services": [
            "dermatology clinic",
            "dermatologist consultation",
            "acne clinic",
            "rosacea clinic",
            "eczema clinic",
            "psoriasis clinic",
            "skin condition consultation",
        ],
        "treatments": [
            "acne treatment",
            "rosacea treatment",
            "eczema treatment",
            "psoriasis treatment",
            "dermatitis treatment",
            "scar treatment",
            "acne scarring treatment",
            "pigmentation treatment",
            "melasma treatment",
        ],
        "conditions": [
            "acne",
            "rosacea",
            "eczema",
            "atopic eczema",
            "atopic dermatitis",
            "psoriasis",
            "dermatitis",
            "contact dermatitis",
            "seborrhoeic dermatitis",
            "hyperpigmentation",
            "melasma",
            "skin condition",
            "skin conditions",
            "dermatology",
            "dermatologist",
            "acne scarring",
        ],
    },
    "hair_loss": {
        "services": [
            "hair loss clinic",
            "hair clinic",
            "hair restoration clinic",
            "hair loss consultation",
            "hair transplant clinic",
        ],
        "treatments": [
            "hair loss treatment",
            "hair thinning treatment",
            "hair regrowth",
            "hair restoration",
            "prp hair",
            "prp hair treatment",
            "platelet rich plasma hair",
            "hair transplant",
            "fue hair transplant",
        ],
        "conditions": [
            "hair loss",
            "hair thinning",
            "thinning hair",
            "alopecia",
            "androgenetic alopecia",
            "male pattern baldness",
            "female pattern hair loss",
        ],
        "products": [
            "minoxidil",
            "finasteride",
            "dutasteride",
            "regane",
            "propecia",
        ],
    },
    "weight_management": {
        "services": [
            "weight loss clinic",
            "weight management clinic",
            "medical weight loss clinic",
            "weight management service",
            "weight loss consultation",
            "obesity clinic",
        ],
        "treatments": [
            "weight loss",
            "weight management",
            "medical weight loss",
            "weight loss treatment",
            "obesity management",
            "obesity treatment",
            "weight loss injections",
        ],
        "products": [
            "wegovy",
            "mounjaro",
            "saxenda",
            "orlistat",
            "semaglutide",
            "tirzepatide",
            "liraglutide",
            "mysimba",
        ],
    },
    "body_contouring": {
        "services": [
            "body contouring clinic",
            "body sculpting clinic",
            "fat freezing clinic",
        ],
        "treatments": [
            "body contouring",
            "body sculpting",
            "fat reduction",
            "fat freezing",
            "non-surgical fat reduction",
            "cryolipolysis",
            "coolsculpting",
            "cavitation",
            "lipolysis",
            "fat dissolving",
            "aqualyx",
            "lemon bottle",
            "cellulite treatment",
        ],
    },
}

# Third-party directories that get penalties or are filtered
DIRECTORY_DOMAINS = [
    "yell.com",
    "nhs.uk",
    "111.nhs.uk",
    "cylex-uk.co.uk",
    "thephonebook.bt.com",
    "endole.co.uk",
    "companieshouse.gov.uk",
    "facebook.com",
    "instagram.com",
    "linkedin.com",
    "twitter.com",
    "x.com",
    "yelp.co.uk",
    "thomsonlocal.com",
    "checkatrade.com",
    "trustpilot.com",
    "google.com",
    "bing.com",
    "duckduckgo.com",
    "allinlondon.co.uk",
    "scoot.co.uk",
    "touchlocal.com",
    "chemistanddruggist.co.uk",
    "pharmacy2u.co.uk",
]

# Scoring Weights
WEIGHTS = {
    # Identity Points
    "EXACT_NAME_MATCH": 30,
    "SIMILAR_NAME_MATCH": 15,
    "EXACT_POSTCODE_MATCH": 30,
    "PARTIAL_POSTCODE_MATCH": 15,
    "TOWN_MATCH": 10,
    "OFFICIAL_DOMAIN": 15,
    "DIRECTORY_PENALTY": -15,

    # Evidence Type Points (Service/Clinic mention gives higher certainty than standalone product)
    "SERVICE_EVIDENCE": 25,
    "TREATMENT_EVIDENCE": 20,
    "PRODUCT_EVIDENCE": 8,
    "CONDITION_EVIDENCE": 10,
    "BRAND_EVIDENCE": 12,

    # Category Priority Multipliers
    "BOTOX_EVIDENCE": 25,
    "ANTI_WRINKLE_EVIDENCE": 20,
    "FILLER_EVIDENCE": 20,
    "AESTHETIC_EVIDENCE": 15,
    "SKIN_CONDITION_EVIDENCE": 10,
    "HAIR_LOSS_EVIDENCE": 10,
    "WEIGHT_LOSS_EVIDENCE": 10,
    "BODY_CONTOURING_EVIDENCE": 10,

    # Live Scrape Boost
    "WEBSITE_VERIFIED_BOOST": 15,
}

# Identity Gate Minimum Threshold: To be VERIFIED, must have solid identity proof
IDENTITY_GATE_MINIMUM_SCORE = 30

# Confidence Classification Thresholds
THRESHOLDS = {
    "HIGH": 80,
    "MEDIUM": 55,
    "LOW": 30,
}
