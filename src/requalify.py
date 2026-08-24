import argparse
import re
import sys
from pathlib import Path
from typing import Dict, Any, List

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.excel_reader import load_and_preprocess_pharmacies
from src.search import SearchEngine
from src.verifier import WebpageVerifier
from src.identity import verify_identity
from src.nhs_filter import evaluate_nhs_status, NHS_STATUS_NHS
from src.icp_classifier import check_chain_blacklist, evaluate_strict_icp
from src.config import (
    PROGRESS_STATE_FILE,
    STATUS_SKIPPED_NHS,
    STATUS_DISCARD_CHAIN,
    STATUS_TIER_1_SUPPLIER,
    STATUS_TIER_2_CLINIC,
    STATUS_TIER_3_PRIVATE,
    STATUS_NO_TARGET,
)
from src.utils import load_json_file, save_json_file, logger
from src.exporter import export_results_to_excel
import datetime


def find_cached_results(cache: Dict[str, Any], trading_name: str, postcode: str, town: str = "") -> List[Dict[str, Any]]:
    """Finds cached SERP results matching the pharmacy by name and postcode or town."""
    name_norm = trading_name.strip().lower()
    pc_norm = postcode.strip().lower().replace(" ", "")
    town_norm = town.strip().lower()

    # 1. Name + Postcode Match in Cache Key
    for key, val in cache.items():
        key_lower = key.lower()
        key_no_space = key_lower.replace(" ", "")
        if name_norm in key_lower and pc_norm in key_no_space:
            if isinstance(val, dict) and "results" in val:
                return val["results"]
            elif isinstance(val, list):
                return val

    # 2. Name + Town Match in Cache Key
    if town_norm:
        for key, val in cache.items():
            key_lower = key.lower()
            if name_norm in key_lower and town_norm in key_lower:
                if isinstance(val, dict) and "results" in val:
                    return val["results"]
                elif isinstance(val, list):
                    return val

    return []


def requalify_cached_dataset(start_idx: int = 1, end_idx: int = 5000):
    """Re-evaluates the specified slice of pharmacies (e.g. 1 to 5000) using the updated 3-Tier Private & Aesthetic ICP taxonomy at 0 API cost."""
    print("\n" + "=" * 70)
    print(f"  EXPANDED RE-QUALIFICATION: Pharmacies {start_idx} to {end_idx} (0 API Cost)")
    print("=" * 70)

    df, loaded_path = load_and_preprocess_pharmacies()
    total_in_file = len(df)
    
    # 0-indexed slicing for DataFrame
    slice_start = max(0, start_idx - 1)
    slice_end = min(total_in_file, end_idx)
    df_slice = df.iloc[slice_start:slice_end].copy()

    search_engine = SearchEngine(provider="serper", api_key="dummy_key_for_cache_only") if not search_engine_has_key() else SearchEngine(provider="serper")
    web_verifier = WebpageVerifier()

    requalified_records = {}
    results_list = []
    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    print(f"  Loaded dataset: {loaded_path.name} ({total_in_file} total records)")
    print(f"  Processing rows {start_idx} to {slice_end} ({len(df_slice)} pharmacies) from search cache...\n")

    for idx, row in df_slice.iterrows():
        p_id = row["pharmacy_id"]
        row_dict = row.to_dict()
        t_name = str(row.get("Trading Name", "")).strip()
        o_name = str(row.get("Owner Name", "")).strip()
        postcode = str(row.get("Postcode", "")).strip()
        town = str(row.get("Town", "")).strip()
        address = str(row.get("Address", "")).strip()
        premises_type = str(row.get("Premises Type", "")).strip()

        # 1. Institutional Pre-Filter (Prisons, internal hospital dispensaries)
        nhs_res = evaluate_nhs_status(row_dict)
        if nhs_res.is_nhs:
            skipped_row = {
                "Pharmacy ID": p_id,
                "Trading Name": t_name,
                "Owner Name": o_name,
                "Address": address,
                "Town": town,
                "Postcode": postcode,
                "Premises Type": premises_type,
                "NHS Status": NHS_STATUS_NHS,
                "Classification": STATUS_SKIPPED_NHS,
                "ICP Tier": "DISCARD_INSTITUTIONAL",
                "Qualification Reason": nhs_res.reason,
                "Evidence Snippet": nhs_res.evidence,
                "Status": STATUS_SKIPPED_NHS,
                "Processed At": now_iso,
            }
            requalified_records[p_id] = skipped_row
            results_list.append(skipped_row)
            continue

        # 2. Chain Blacklist Filter
        is_chain, chain_name = check_chain_blacklist(t_name, o_name)
        if is_chain:
            chain_row = {
                "Pharmacy ID": p_id,
                "Trading Name": t_name,
                "Owner Name": o_name,
                "Address": address,
                "Town": town,
                "Postcode": postcode,
                "Premises Type": premises_type,
                "NHS Status": "COMMUNITY_CHAIN",
                "Classification": STATUS_DISCARD_CHAIN,
                "ICP Tier": "DISCARD_CHAIN",
                "Qualification Reason": f"Major High-Street Community Chain ({chain_name})",
                "Evidence Snippet": f"Matches blacklisted chain: {chain_name}",
                "Status": STATUS_DISCARD_CHAIN,
                "Processed At": now_iso,
            }
            requalified_records[p_id] = chain_row
            results_list.append(chain_row)
            continue

        # 3. Retrieve Cached SERP Results
        cached_serp = find_cached_results(search_engine.cache, t_name, postcode, town)

        if not cached_serp:
            std_row = {
                "Pharmacy ID": p_id,
                "Trading Name": t_name,
                "Owner Name": o_name,
                "Address": address,
                "Town": town,
                "Postcode": postcode,
                "Premises Type": premises_type,
                "NHS Status": "COMMUNITY_ELIGIBLE",
                "Classification": STATUS_NO_TARGET,
                "ICP Tier": "NO_TARGET",
                "Confidence Score": 0,
                "Aesthetics Detected": "NO",
                "Dermatology Detected": "NO",
                "Weight Loss Detected": "NO",
                "Private Prescriptions Detected": "NO",
                "Supply Signals Detected": "NO",
                "Matched Aesthetics": "",
                "Matched Dermatology": "",
                "Matched Weight Loss": "",
                "Matched Private Prescriptions": "",
                "Matched Supply Signals": "",
                "Identity Score": 0,
                "Name Match": "NO",
                "Postcode Match": "NONE",
                "Town Match": "NO",
                "Official Domain": "NO",
                "Evidence Title": "",
                "Evidence Snippet": "No cached search results available.",
                "Evidence URL": "",
                "Deep Verification": "NO",
                "Verification Status": "SERP_NO_RESULTS",
                "Verification URL": "",
                "Qualification Reason": "Standard community dispensing pharmacy (no private signals in cache)",
                "Processed At": now_iso,
                "Status": "COMPLETED",
            }
            requalified_records[p_id] = std_row
            results_list.append(std_row)
            continue

        # 4. Identity Verification
        identity = verify_identity(t_name, postcode, town, cached_serp)

        # 5. Extract Snippets & Evaluate Strict ICP
        combined_snippets = " ".join([f"{r.get('title', '')} {r.get('snippet', '')}" for r in cached_serp])
        icp_res = evaluate_strict_icp(
            trading_name=t_name,
            owner_name=o_name,
            search_snippets=combined_snippets,
            page_text="",
        )

        # 6. Identity Gate
        if icp_res.is_qualified_icp:
            if identity.identity_score < 30 and not identity.is_exact_name and not identity.is_similar_name:
                icp_res.is_qualified_icp = False
                icp_res.icp_tier = "NO_TARGET"
                icp_res.qualification_reason = "Discarded: Weak identity match"

        # Determine score & classification
        if icp_res.icp_tier == "TIER_1_SUPPLIER":
            score = 100
            classification = STATUS_TIER_1_SUPPLIER
        elif icp_res.icp_tier == "TIER_2_CLINIC":
            score = 90 if identity.is_exact_name else 85
            classification = STATUS_TIER_2_CLINIC
        elif icp_res.icp_tier == "TIER_3_PRIVATE":
            score = 75 if identity.is_exact_name else 70
            classification = STATUS_TIER_3_PRIVATE
        else:
            score = 0
            classification = STATUS_NO_TARGET

        best_item = identity.best_matching_item
        evidence_snippet = icp_res.evidence_snippet or best_item.get("snippet", "")
        target_url = best_item.get("url", "") or best_item.get("link", "")

        processed_row = {
            "Pharmacy ID": p_id,
            "Trading Name": t_name,
            "Owner Name": o_name,
            "Address": address,
            "Town": town,
            "Postcode": postcode,
            "Premises Type": premises_type,
            "NHS Status": "COMMUNITY_ELIGIBLE",
            "Classification": classification,
            "ICP Tier": icp_res.icp_tier,
            "Confidence Score": score,
            "Aesthetics Detected": "YES" if icp_res.has_aesthetics else "NO",
            "Dermatology Detected": "YES" if icp_res.has_dermatology else "NO",
            "Weight Loss Detected": "YES" if icp_res.has_weight_loss else "NO",
            "Private Prescriptions Detected": "YES" if icp_res.has_private_prescriptions else "NO",
            "Supply Signals Detected": "YES" if icp_res.has_wholesale_b2b else "NO",
            "Matched Aesthetics": ", ".join(icp_res.matched_aesthetics),
            "Matched Dermatology": ", ".join(icp_res.matched_dermatology),
            "Matched Weight Loss": ", ".join(icp_res.matched_weight_loss),
            "Matched Private Prescriptions": ", ".join(icp_res.matched_private_prescriptions),
            "Matched Supply Signals": ", ".join(icp_res.matched_wholesale_b2b),
            "Identity Score": identity.identity_score,
            "Name Match": "EXACT" if identity.is_exact_name else ("SIMILAR" if identity.is_similar_name else "NO"),
            "Postcode Match": identity.postcode_match_type,
            "Town Match": "YES" if identity.town_matched else "NO",
            "Official Domain": "YES" if identity.is_official_domain else "NO",
            "Evidence Title": best_item.get("title", ""),
            "Evidence Snippet": evidence_snippet,
            "Evidence URL": target_url,
            "Deep Verification": "NO",
            "Verification Status": "SERP_SNIPPETS",
            "Verification URL": "",
            "Qualification Reason": icp_res.qualification_reason,
            "Processed At": now_iso,
            "Status": "COMPLETED",
        }
        requalified_records[p_id] = processed_row
        results_list.append(processed_row)

    # Save clean checkpoint
    save_json_file(PROGRESS_STATE_FILE, {
        "metrics": {
            "total_requalified": len(results_list),
            "serper_queries_used": 0,
            "cached_queries_used": len(results_list),
        },
        "records": requalified_records,
    })

    # Export clean Excel files
    out_file = export_results_to_excel(results_list)

    tier1 = sum(1 for r in results_list if r.get("Classification") == STATUS_TIER_1_SUPPLIER)
    tier2 = sum(1 for r in results_list if r.get("Classification") == STATUS_TIER_2_CLINIC)
    tier3 = sum(1 for r in results_list if r.get("Classification") == STATUS_TIER_3_PRIVATE)
    chains = sum(1 for r in results_list if r.get("Classification") == STATUS_DISCARD_CHAIN)
    institutional = sum(1 for r in results_list if r.get("Classification") == STATUS_SKIPPED_NHS)
    no_target = sum(1 for r in results_list if r.get("Classification") == STATUS_NO_TARGET)

    print("\n" + "=" * 70)
    print("  RE-QUALIFICATION & EXCEL EXPORT COMPLETE")
    print("=" * 70)
    print(f"  Processed Rows {start_idx} to {slice_end}     : {len(results_list)}")
    print(f"  [TIER 1] Aesthetic & B2B Hubs         : {tier1}")
    print(f"  [TIER 2] Aesthetic & Derma Clinics    : {tier2}")
    print(f"  [TIER 3] General Private Prescribing  : {tier3}")
    print(f"  [TOTAL QUALIFIED TARGETS]             : {tier1 + tier2 + tier3}")
    print(f"  [DISCARDED] High-Street Chains        : {chains}")
    print(f"  [DISCARDED] Institutional / Prison    : {institutional}")
    print(f"  [STANDARD]  Dispensaries (No ICP)     : {no_target}")
    print("\n  Generated Excel Files in data/output/:")
    print(f"    1. {out_file.name} (Multi-Sheet Master)")
    print("    2. Qualified_Private_And_Aesthetic_Targets.xlsx (All Qualified Targets)")
    print("    3. Tier_1_Aesthetic_B2B_Hubs.xlsx")
    print("    4. Tier_2_Aesthetic_Derma_Clinics.xlsx")
    print("    5. Tier_3_Private_Prescriptions.xlsx")
    print("=" * 70 + "\n")


def search_engine_has_key():
    from src.config import SERPER_API_KEY
    return bool(SERPER_API_KEY)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Re-qualify cached pharmacy dataset")
    parser.add_argument("--start", type=int, default=1, help="Start row index (1-based, default: 1)")
    parser.add_argument("--end", type=int, default=5000, help="End row index (1-based, default: 5000)")
    args = parser.parse_args()

    requalify_cached_dataset(start_idx=args.start, end_idx=args.end)
