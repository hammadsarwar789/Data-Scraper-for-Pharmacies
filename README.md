# UK Private & Aesthetic Pharmacy Intelligence Pipeline

A production-grade Python data enrichment, scraping, and intelligence pipeline designed to scan registered UK pharmacy records (13,300+ GPhC premises list), filter out high-street chains and pure institutional facilities, capture private prescription recommendations (regardless of NHS contract status), verify clinical dermatology, medical aesthetics, and lifestyle treatments (e.g. Botox, dermal fillers, skin boosters, medical weight loss like Wegovy/Mounjaro), and export categorized leads into multi-sheet and dedicated sales-ready Excel workbooks.

---

## Table of Contents

- [Executive Summary](#executive-summary)
- [3-Tier Ideal Customer Profile (ICP) Framework](#3-tier-ideal-customer-profile-icp-framework)
- [Pipeline Architecture & 3-Stage Workflow](#pipeline-architecture--3-stage-workflow)
- [Expanded Medical, Private Rx & Lifestyle Taxonomy](#expanded-medical-private-rx--lifestyle-taxonomy)
- [Search Query Strategy](#search-query-strategy)
- [Identity Verification & Scoring Model](#identity-verification--scoring-model)
- [Production & Cost-Guard Safety Rules](#production--cost-guard-safety-rules)
- [Project Directory Structure](#project-directory-structure)
- [Installation & Setup](#installation--setup)
- [Command-Line Interface (CLI) Usage](#command-line-interface-cli-usage)
- [Zero-Cost Re-qualification Engine](#zero-cost-re-qualification-engine)
- [Excel Output Deliverables & Data Schema](#excel-output-deliverables--data-schema)
- [Testing & Quality Assurance](#testing--quality-assurance)

---

## Executive Summary

The UK General Pharmaceutical Council (GPhC) registers over 13,300 pharmacy premises. While many pharmacies operate with NHS dispensing contracts, a growing segment generates high-margin revenue from **private cash clinics**, **independent prescribing**, **clinical dermatology**, **medical aesthetics**, **weight loss programs**, and **B2B clinic supply**.

This pipeline automates the entire qualification lifecycle:
1. **Ingests & standardizes** raw GPhC premises registers.
2. **Relaxed Institutional Filter**: Retains commercial community pharmacies (even with NHS contracts) while discarding pure statutory non-commercial institutions (prisons and internal hospital trust dispensaries) at **0 API cost**.
3. **Chain Blacklist Filter**: Automatically drops 50+ high-street retail pharmacy chains (*Boots, Superdrug, Well, Rowlands, Lloyds, supermarket dispensaries*) at **0 API cost**.
4. **Adaptive Multi-Term SERP Search**: Executes targeted search queries capturing aesthetics, private prescriptions, dermatology, and weight loss signals.
5. **RapidFuzz Identity Engine**: Verifies trading name similarity, outward/inward postcode matching, and town heuristics to avoid attributing nearby beauty salons.
6. **3-Tier ICP Qualification Engine**: Distinguishes Tier 1 B2B Aesthetic Hubs, Tier 2 Aesthetic & Derma Clinics, and Tier 3 Private Prescribing Dispensaries.
7. **Multi-Sheet & Individual Excel Output**: Generates both styled master workbooks and standalone single-tier Excel spreadsheets.

---

## 3-Tier Ideal Customer Profile (ICP) Framework

```text
┌────────────────────────────────────────────────────────────────────────┐
│                   REGISTERED UK PHARMACY RECORD                        │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
       [INSTITUTIONAL PRE-FILTER]             [CHAIN BLACKLIST]
        Prisons & Hospital Internal       Boots / Superdrug / Well / etc.
                    │                               │
                    ▼                               ▼
        [DISCARD_INSTITUTIONAL]              [DISCARD_CHAIN]
            (0 API Credits)                  (0 API Credits)
                    │                               │
                    └───────────────┬───────────────┘
                                    │ (Eligible Community Candidates)
                                    ▼
                         [EXPANDED SERP SEARCH]
               (Aesthetic OR Botox OR "Private Prescription"
                     OR Derma OR "Weight Loss")
                                    │
                                    ▼
                      [RAPIDFUZZ IDENTITY MATCHING]
                     Name + Postcode + Town + Domain
                                    │
                                    ▼
               [EXPANDED 5-CATEGORY TAXONOMY CLASSIFIER]
                                    │
         ┌──────────────────────────┼──────────────────────────┐
         │                          │                          │
         ▼                          ▼                          ▼
 [TIER 1 GOLD HUB]         [TIER 2 SILVER CLINIC]    [TIER 3 BRONZE DISPENSARY]
 Verified Aesthetics /     Verified Botox, Fillers,  General Private Prescriptions,
 Derma + Wholesale B2B     Derma, or Weight Loss     Independent Prescribing Clinic
         │                          │                          │
         └──────────────────────────┼──────────────────────────┘
                                    │
                                    ▼
                     [STANDARD COMMUNITY DISPENSARY]
                      (No Private / Aesthetic Signals)
```

| ICP Tier | Status Code | Category | Qualification Criteria |
| :--- | :--- | :--- | :--- |
| **Tier 1 (Gold)** | `tier_1_supplier` | **Aesthetic & B2B Hub** | Verified aesthetics/dermatology **AND** B2B wholesale / prescriber supply signals (*"trade account"*, *"clinic supply"*, *"prescriber dispensing"*, *"practitioner portal"*). |
| **Tier 2 (Silver)** | `tier_2_clinic` | **Aesthetic, Derma & Private Clinic** | Verified medical aesthetics (*Botox, dermal fillers, lip fillers, Profhilo*), clinical dermatology (*acne, eczema, chemical peels*), or medical weight loss (*Wegovy, Mounjaro, Saxenda*). |
| **Tier 3 (Bronze)** | `tier_3_private` | **General Private Rx Dispensary** | Verified private prescribing services (*"private prescription"*, *"private clinic"*, *"independent prescriber"*, *"online consultation"*), but no advanced injectables. |
| **Discarded Chains** | `discard_chain` | **High-Street Retail Chains** | Matches curated 50+ chain blacklist (*Boots, Superdrug, Well, Rowlands, Lloyds, Asda, Tesco, Morrisons, Sainsburys, Day Lewis, Cohens*, etc.). |
| **Discarded Institutional** | `skipped_nhs` | **Prisons & Hospital Dispensaries** | Pure statutory non-commercial institutional facilities (HMP prisons, internal hospital trust dispensaries). |
| **Standard Community** | `no_target` | **Standard NHS Dispensary** | Independent community pharmacy with no private prescribing, derma, or aesthetic services detected. |

---

## Expanded Medical, Private Rx & Lifestyle Taxonomy

The taxonomy in [`src/config.py`](file:///d:/Data%20scraper%20for%20pharmacies/src/config.py) encompasses five distinct categories:

### 1. Private Prescriptions & General Private Clinics (`private_prescriptions`)
- `private prescription(s)`
- `private clinic`
- `prescribing service`
- `independent prescriber`
- `online consultation`
- `walk-in clinic`
- `private gp service` / `private doctor`
- `travel clinic` / `phlebotomy clinic` / `blood testing clinic`

### 2. Clinical Dermatology & Skin Aesthetics (`dermatology_skin`)
- `dermatology` / `skin clinic`
- `acne treatment` / `acne scarring`
- `pigmentation` / `melasma`
- `eczema clinic` / `rosacea`
- `chemical peel(s)` / `microneedling`
- `skin booster(s)` / `skin rejuvenation`
- `profhilo` / `polynucleotide(s)` / `plenhyage` / `ameela` / `nucleofill` / `lumi eyes` / `seventy hyal` / `sunekos` / `jalupro` / `hydrafacial`

### 3. Medical Weight Loss & Lifestyle (`weight_loss_lifestyle`)
- `weight loss` / `weight loss clinic` / `medical weight management`
- `wegovy` / `mounjaro` / `ozempic` / `saxenda`
- `tirzepatide` / `semaglutide` / `liraglutide`
- `mysimba` / `orlistat`
- `weight loss injections`

### 4. Aesthetics & Botulinum Toxins (`aesthetics_botox`)
- `botox` / `botox clinic` / `botox injections` / `botulinum toxin`
- `anti-wrinkle` / `wrinkle relaxing`
- `dermal filler(s)` / `lip filler(s)` / `cheek filler(s)` / `jawline filler` / `tear trough`
- `juvederm` / `restylane` / `teosyal` / `belotero` / `revolax` / `sculptra` / `radiesse` / `ellanse`
- `azzalure` / `bocouture` / `dysport` / `alluzience` / `vistabel`
- `aqualyx` / `lemon bottle` / `fat dissolving` / `desoface` / `desobody`

### 5. B2B Wholesale & Prescriber Supply (`wholesale_b2b`)
- `trade account(s)`
- `clinic supply` / `clinic supplies`
- `practitioner supply` / `practitioner portal` / `practitioners only`
- `aesthetic wholesaler` / `pharmacy wholesale`
- `prescriber dispensing` / `prescriber services` / `prescriber ordering`
- `dispensing for prescribers` / `order aesthetics online` / `aesthetic distribution`

---

## Search Query Strategy

The search engine in [`src/search.py`](file:///d:/Data%20scraper%20for%20pharmacies/src/search.py) dynamically generates broad yet high-intent queries:

- **Primary Query (High Precision + Broad Modalities)**:
  ```text
  "{Trading Name}" "{Postcode}" (aesthetic OR botox OR "private prescription" OR derma OR "weight loss")
  ```

- **Adaptive Fallback Query (Locality Expansion)**:
  ```text
  "{Trading Name}" "{Town}" ("aesthetic clinic" OR "private clinic" OR dermatology)
  ```

---

## Identity Verification & Scoring Model

To avoid attributing nearby unrelated beauty salons or clinics, the engine calculates a multi-factor **Identity Score** (0–100):

$$\text{Identity Score} = S_{\text{name}} + S_{\text{postcode}} + S_{\text{town}} + S_{\text{domain}} - P_{\text{directory}}$$

```text
Identity Criteria Breakdown:
  ├── Exact Trading Name Match         : +30 pts
  ├── Similar Name Match (Fuzz ≥ 75)   : +15 pts
  ├── Exact Postcode Match (Out+In)    : +30 pts
  ├── Partial Postcode Match (Outward) : +15 pts
  ├── Town / City Match                : +10 pts
  ├── Official Pharmacy Domain Match   : +15 pts
  └── Directory / Aggregator Penalty   : -15 pts (Yell, NHS 111, Cylex, Yelp, etc.)
```

### Identity Gate Rule:
If identity score $< 30$ and name match fails, the record is discarded to `NO_TARGET` (*"Discarded: Weak identity match"*), ensuring only genuinely verified pharmacies receive target classifications.

---

## Production & Cost-Guard Safety Rules

| # | Production Rule | Safety Guarantee |
| :-: | :--- | :--- |
| **1** | **Institutional Early Exit (0 Cost)** | Pure prisons and hospital internal dispensaries are skipped before search queries. |
| **2** | **Chain Blacklist Filter (0 Cost)** | Discards 50+ retail chains before making any API calls. |
| **3** | **Disk Query Caching (0 Repeated Spend)** | All search queries are saved to `cache/search_results.json`. Repeated runs cost 0 credits. |
| **4** | **Quota Exhaustion Circuit Breaker** | Automatically halts on HTTP 429/403/Quota Limit, flushes progress state, and exports Excel reports. |
| **5** | **Atomic Checkpoint Persistence** | Checkpoint written to `cache/progress_state.json` after every pharmacy via `fsync()` atomic replacement. |
| **6** | **Query Budget Limit** | Set `--max-queries N` to cap maximum paid API calls per batch. |
| **7** | **Zero-Cost Re-qualification** | Run `py src/requalify.py` to re-score cached data against updated taxonomy in seconds at **0 API cost**. |

---

## Project Directory Structure

```text
pharmacy-aesthetic-finder/
│
├── data/
│   ├── input/
│   │   └── Registered-Premises-List.xlsx       # GPhC raw input premises register
│   └── output/
│       ├── Aesthetic_Pharmacies_Verified.xlsx  # Master multi-sheet categorized workbook
│       ├── Qualified_Private_And_Aesthetic_Targets.xlsx # Consolidated Tier 1 + 2 + 3 leads
│       ├── Tier_1_Aesthetic_B2B_Hubs.xlsx      # Standalone Tier 1 B2B leads
│       ├── Tier_2_Aesthetic_Derma_Clinics.xlsx # Standalone Tier 2 Clinic leads
│       └── Tier_3_Private_Prescriptions.xlsx   # Standalone Tier 3 Private Rx leads
│
├── cache/
│   ├── search_results.json                     # Persistent SERP response cache
│   ├── progress_state.json                     # Atomic checkpoint state & query counter
│   └── website_cache.json                      # Live scraped webpage cache
│
├── logs/
│   └── processing.log                          # Comprehensive execution logs
│
├── src/
│   ├── __init__.py
│   ├── config.py                               # 5-category taxonomy, status constants, weights
│   ├── nhs_filter.py                           # Relaxed institutional filter (Prisons / Hospitals)
│   ├── icp_classifier.py                       # 3-Tier qualification & chain blacklist engine
│   ├── excel_reader.py                         # Postcode normalizer & header detector
│   ├── search.py                               # Serper API, DuckDuckGo search, Credit Guard
│   ├── identity.py                             # RapidFuzz name & postcode identity verification
│   ├── classifier.py                           # Categorized regex treatment extractor
│   ├── scorer.py                               # Weighted scoring with Identity Gate
│   ├── verifier.py                             # Live webpage scraper
│   ├── exporter.py                             # Master multi-sheet & single-tier Excel generator
│   ├── requalify.py                            # Zero-cost cached dataset re-qualification engine
│   ├── utils.py                                # Atomic JSON persistence & logger setup
│   └── main.py                                 # CLI entry point & batch orchestrator
│
├── tests/
│   ├── test_nhs_filter.py
│   ├── test_classifier.py
│   ├── test_identity.py
│   ├── test_scorer.py
│   ├── test_reader.py
│   ├── test_credit_handling.py
│   ├── test_pipeline.py
│   └── test_reader_and_search.py
│
├── .env.example
├── .env
├── requirements.txt
└── README.md
```

---

## Installation & Setup

### 1. Prerequisites
- Python 3.10+
- Git

### 2. Install Dependencies
```powershell
py -m pip install -r requirements.txt
```

### 3. Configure API Key
Open `.env` and configure your Serper.dev key:
```env
SERPER_API_KEY=your_serper_api_key_here
DEFAULT_SEARCH_PROVIDER=serper
```

---

## Command-Line Interface (CLI) Usage

### A. Dry Run Preview (0 API Calls)
```powershell
py src/main.py --dry-run
```

### B. Proof of Concept Sample Run
```powershell
py src/main.py --sample 50
```

### C. Run Full Dataset with Auto-Resume
```powershell
py src/main.py --resume
```

### D. Run with Query Budget Limit
```powershell
py src/main.py --max-queries 250
```

### E. Run Free Search Provider (DuckDuckGo)
```powershell
py src/main.py --provider ddgs --sample 30
```

---

## Zero-Cost Re-qualification Engine

To re-classify and re-export all cached search data against the expanded Private Rx, Dermatology, Weight Loss, and B2B taxonomy:
```powershell
py src/requalify.py
```

---

## Excel Output Deliverables & Data Schema

The pipeline exports the following spreadsheets in `data/output/`:

1. **`Aesthetic_Pharmacies_Verified.xlsx`** (Master Multi-Sheet Workbook):
   - `Tier 1 Aesthetic & B2B Hubs`
   - `Tier 2 Aesthetic & Clinic`
   - `Tier 3 Private Rx Dispensary`
   - `Standard Community (No ICP)`
   - `Chains Discarded`
   - `Institutional Skipped`
   - `Errors & Other Skipped`

2. **`Qualified_Private_And_Aesthetic_Targets.xlsx`**:
   - Single consolidated sheet combining **all Tier 1, Tier 2, and Tier 3 qualified targets**.

3. **Separate Individual Tier Files**:
   - `Tier_1_Aesthetic_B2B_Hubs.xlsx`
   - `Tier_2_Aesthetic_Derma_Clinics.xlsx`
   - `Tier_3_Private_Prescriptions.xlsx`

### Output Columns Data Dictionary

| Column Name | Description | Example Value |
| :--- | :--- | :--- |
| `Pharmacy ID` | Unique deterministic identifier | `harley_street_w1g6al` |
| `Trading Name` | Pharmacy trading name | `Harley Street Pharmacy` |
| `Owner Name` | Registered owner / corporate entity | `Harley Medical Limited` |
| `Postcode` | Normalized UK postcode | `W1G 6AL` |
| `Town` | Town or city | `London` |
| `Classification` | Pipeline classification status | `tier_1_supplier`, `tier_2_clinic`, `tier_3_private` |
| `ICP Tier` | Target tier | `TIER_1_SUPPLIER`, `TIER_2_CLINIC`, `TIER_3_PRIVATE` |
| `Confidence Score` | Weighted score (0–100) | `100`, `90`, `75` |
| `Qualification Reason` | Reason for tier assignment | `Tier 1 Aesthetic & B2B Hub: Stocks botox with Trade Account` |
| `Aesthetics Detected` | Whether Botox/fillers were found | `YES` / `NO` |
| `Dermatology Detected`| Whether derma/skin treatments were found | `YES` / `NO` |
| `Weight Loss Detected` | Whether Wegovy/Mounjaro was found | `YES` / `NO` |
| `Private Prescriptions Detected` | Whether private prescribing was found | `YES` / `NO` |
| `Supply Signals Detected` | Whether B2B trade supply was found | `YES` / `NO` |
| `Matched Aesthetics` | List of matched aesthetic terms | `botox, dermal fillers, profhilo` |
| `Matched Dermatology`| List of matched dermatology terms | `acne treatment, chemical peels` |
| `Matched Weight Loss`| List of matched weight loss terms | `mounjaro, wegovy, weight loss clinic` |
| `Matched Private Prescriptions` | List of matched private Rx terms | `private prescription, private clinic` |
| `Matched Supply Signals` | List of matched wholesale terms | `trade account, clinic supply` |
| `Identity Score` | RapidFuzz identity verification score | `85` |
| `Evidence Snippet` | Matched evidence text from SERP | `Offering private aesthetic prescriptions & trade supplies...` |
| `Evidence URL` | Source URL of evidence | `https://harleystreetpharmacy.com/aesthetics` |
| `Processed At` | ISO timestamp of enrichment | `2026-08-23 18:00:00` |

---

## Testing & Quality Assurance

Run all 24 unit and integration tests:
```powershell
py -m pytest
```
