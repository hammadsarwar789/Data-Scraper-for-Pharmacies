import argparse
import datetime
import sys
from pathlib import Path
from typing import Dict, Any, List
from tqdm import tqdm

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import (
    PROGRESS_STATE_FILE,
    DEFAULT_SEARCH_PROVIDER,
    DEFAULT_OUTPUT_FILE,
    STATUS_ERROR,
    STATUS_SKIPPED,
    STATUS_SKIPPED_NHS,
    STATUS_TIER_1_SUPPLIER,
    STATUS_TIER_2_CLINIC,
    STATUS_TIER_3_PRIVATE,
    STATUS_DISCARD_CHAIN,
    STATUS_NO_TARGET,
)
from src.utils import load_json_file, save_json_file, logger
from src.excel_reader import load_and_preprocess_pharmacies
from src.nhs_filter import evaluate_nhs_status, NHS_STATUS_NHS
from src.icp_classifier import check_chain_blacklist, evaluate_strict_icp
from src.search import SearchEngine, CreditExhaustedException, MaxQueriesReachedException
from src.identity import verify_identity
from src.verifier import WebpageVerifier
from src.exporter import export_results_to_excel


def process_single_pharmacy(
    row: Dict[str, Any],
    search_engine: SearchEngine,
    web_verifier: WebpageVerifier,
    deep_verify: bool = False
) -> Dict[str, Any]:
    """Runs a single pharmacy record through search, identity verification, and strict ICP qualification."""
    pharmacy_id = row.get("pharmacy_id", "")
    trading_name = str(row.get("Trading Name", "")).strip()
    owner_name = str(row.get("Owner Name", "")).strip()
    postcode = str(row.get("Postcode", "")).strip()
    town = str(row.get("Town", "")).strip()
    address = str(row.get("Address", "")).strip()
    premises_type = str(row.get("Premises Type", "")).strip()
    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    # 1. Primary Query (Aesthetics & Injectables)
    query_1 = search_engine.build_query(trading_name, postcode, town, category="aesthetics", stage=1)
    results = search_engine.query(query_1, num_results=5)

    # 2. Adaptive Secondary Query (if no results and town is present)
    if not results and town:
        query_2 = search_engine.build_query(trading_name, postcode, town, category="aesthetics", stage=2)
        results = search_engine.query(query_2, num_results=3)

    if not results:
        return {
            "Pharmacy ID": pharmacy_id,
            "Trading Name": trading_name,
            "Owner Name": owner_name,
            "Address": address,
            "Town": town,
            "Postcode": postcode,
            "Premises Type": premises_type,
            "NHS Status": "NON_NHS",
            "Classification": STATUS_NO_TARGET,
            "ICP Tier": "NO_TARGET",
            "Confidence Score": 0,
            "Injectables Detected": "NO",
            "Supply Signals Detected": "NO",
            "Matched Injectables": "",
            "Matched Services": "",
            "Matched Supply Signals": "",
            "Identity Score": 0,
            "Name Match": "NO",
            "Postcode Match": "NONE",
            "Town Match": "NO",
            "Official Domain": "NO",
            "Evidence Title": "",
            "Evidence Snippet": "No search results returned.",
            "Evidence URL": "",
            "Deep Verification": "NO",
            "Verification Status": "SERP_NO_RESULTS",
            "Verification URL": "",
            "Qualification Reason": "No online presence found for aesthetic keywords",
            "Processed At": now_iso,
            "Status": "COMPLETED",
        }

    # 3. Identity Verification
    identity = verify_identity(trading_name, postcode, town, results)

    # 4. Extract Search Snippets Text
    combined_snippets = " ".join([f"{r.get('title', '')} {r.get('snippet', '')}" for r in results])

    # 5. Optional Deep Webpage Verification
    page_text = ""
    is_web_verified = False
    verification_status = "SERP_SNIPPETS"
    target_url = identity.best_matching_item.get("url", "") or identity.best_matching_item.get("link", "")

    if deep_verify and target_url and identity.is_similar_name:
        is_web_verified, v_status, web_detection = web_verifier.verify_url(target_url)
        verification_status = v_status
        if is_web_verified:
            page_text = web_verifier.cache.get(target_url.strip().lower(), {}).get("text", "")

    # 6. Strict ICP Evaluation (Injectables + Supply/Wholesale Signals)
    icp_res = evaluate_strict_icp(
        trading_name=trading_name,
        owner_name=owner_name,
        search_snippets=combined_snippets,
        page_text=page_text,
    )

    # 7. Identity Gate Check
    # To be classified as a qualified target, identity MUST be confirmed (cannot be an unrelated salon)
    if icp_res.is_qualified_icp:
        if identity.identity_score < 30 and not identity.is_exact_name and not identity.is_similar_name:
            icp_res.is_qualified_icp = False
            icp_res.icp_tier = "NO_TARGET"
            icp_res.qualification_reason = "Discarded: Weak identity match (search snippet matched unrelated clinic)"

    # Determine score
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

    return {
        "Pharmacy ID": pharmacy_id,
        "Trading Name": trading_name,
        "Owner Name": owner_name,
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
        "Deep Verification": "YES" if is_web_verified else "NO",
        "Verification Status": verification_status,
        "Verification URL": target_url if is_web_verified else "",
        "Qualification Reason": icp_res.qualification_reason,
        "Processed At": now_iso,
        "Status": "COMPLETED",
    }


def run_pipeline(
    input_file: str = None,
    output_file: str = None,
    sample: int = None,
    provider: str = DEFAULT_SEARCH_PROVIDER,
    resume: bool = True,
    deep_verify: bool = False,
    dry_run: bool = False,
    max_queries: int = None,
):
    """Main pipeline execution loop with Chain Blacklist, NHS Pre-filtering, and strict ICP classification."""
    logger.info("=== Starting UK Pharmacy Aesthetic Enrichment Pipeline ===")

    # 1. Load and clean records
    df, loaded_path = load_and_preprocess_pharmacies(input_file)
    if sample and sample > 0:
        df = df.head(sample).copy()
        logger.info(f"Sample limit active: processing first {len(df)} records")

    # 2. Dry Run Mode
    if dry_run:
        print("\n" + "=" * 65)
        print("  DRY RUN PREVIEW (0 API Calls Spent)")
        print("=" * 65)
        print(f"  Input Dataset File: {loaded_path.name}")
        print(f"  Total Valid Records Loaded: {len(df)}")
        nhs_count = 0
        chain_count = 0
        target_candidates = 0
        for idx, row in df.iterrows():
            r_dict = row.to_dict()
            t_name = str(r_dict.get("Trading Name", ""))
            o_name = str(r_dict.get("Owner Name", ""))
            nhs_res = evaluate_nhs_status(r_dict)
            is_chain, c_name = check_chain_blacklist(t_name, o_name)
            if nhs_res.is_nhs:
                nhs_count += 1
            elif is_chain:
                chain_count += 1
            else:
                target_candidates += 1

        print(f"  NHS Confirmed (Auto-Skipped)       : {nhs_count}")
        print(f"  Community Chains (Auto-Blacklisted): {chain_count}")
        print(f"  Private Candidate Pharmacies       : {target_candidates}")
        print("=" * 65)
        print("  Dry run complete. Remove '--dry-run' to execute live pipeline.\n")
        return

    # 3. Setup Components
    search_engine = SearchEngine(provider=provider, max_queries=max_queries)
    web_verifier = WebpageVerifier()

    # Load State Tracker
    state_data = load_json_file(PROGRESS_STATE_FILE) if resume else {}
    records_state: Dict[str, Any] = state_data.get("records", {})
    metrics_state: Dict[str, Any] = state_data.get("metrics", {
        "serper_queries_used": 0,
        "cached_queries_used": 0,
        "nhs_skipped_count": 0,
        "chain_skipped_count": 0,
        "quota_exhausted": False,
    })

    results_list: List[Dict[str, Any]] = []
    quota_stopped = False
    max_limit_stopped = False

    try:
        pbar = tqdm(df.iterrows(), total=len(df), desc="Enriching Pharmacies")
        for idx, row in pbar:
            p_id = row["pharmacy_id"]
            name = str(row.get("Trading Name", ""))[:18]
            pbar.set_postfix({"id": p_id[:12], "name": name})

            # Check if record already completed in progress state
            if resume and p_id in records_state:
                prev_status = records_state[p_id].get("Status")
                if prev_status in ("COMPLETED", STATUS_SKIPPED_NHS, STATUS_DISCARD_CHAIN):
                    results_list.append(records_state[p_id])
                    continue

            row_dict = row.to_dict()
            t_name = str(row.get("Trading Name", "")).strip()
            o_name = str(row.get("Owner Name", "")).strip()
            now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

            # =========================================================
            # STAGE 1: NHS PRE-FILTER (EARLY EXIT - 0 SEARCH CREDITS)
            # =========================================================
            nhs_result = evaluate_nhs_status(row_dict)
            if nhs_result.is_nhs:
                nhs_skipped_row = {
                    "Pharmacy ID": p_id,
                    "Trading Name": t_name,
                    "Owner Name": o_name,
                    "Address": str(row.get("Address", "")).strip(),
                    "Town": str(row.get("Town", "")).strip(),
                    "Postcode": str(row.get("Postcode", "")).strip(),
                    "Premises Type": str(row.get("Premises Type", "")).strip(),
                    "NHS Status": NHS_STATUS_NHS,
                    "Classification": STATUS_SKIPPED_NHS,
                    "ICP Tier": "DISCARD_NHS",
                    "Qualification Reason": nhs_result.reason,
                    "Evidence Snippet": nhs_result.evidence,
                    "Status": STATUS_SKIPPED_NHS,
                    "Processed At": now_iso,
                }
                records_state[p_id] = nhs_skipped_row
                results_list.append(nhs_skipped_row)
                metrics_state["nhs_skipped_count"] = metrics_state.get("nhs_skipped_count", 0) + 1
                save_json_file(PROGRESS_STATE_FILE, {"metrics": metrics_state, "records": records_state})
                continue

            # =========================================================
            # STAGE 2: CHAIN BLACKLIST (EARLY EXIT - 0 SEARCH CREDITS)
            # =========================================================
            is_chain, chain_name = check_chain_blacklist(t_name, o_name)
            if is_chain:
                chain_skipped_row = {
                    "Pharmacy ID": p_id,
                    "Trading Name": t_name,
                    "Owner Name": o_name,
                    "Address": str(row.get("Address", "")).strip(),
                    "Town": str(row.get("Town", "")).strip(),
                    "Postcode": str(row.get("Postcode", "")).strip(),
                    "Premises Type": str(row.get("Premises Type", "")).strip(),
                    "NHS Status": "COMMUNITY_CHAIN",
                    "Classification": STATUS_DISCARD_CHAIN,
                    "ICP Tier": "DISCARD_CHAIN",
                    "Qualification Reason": f"Major High-Street Community Chain ({chain_name})",
                    "Evidence Snippet": f"Matches blacklisted chain: {chain_name}",
                    "Status": STATUS_DISCARD_CHAIN,
                    "Processed At": now_iso,
                }
                records_state[p_id] = chain_skipped_row
                results_list.append(chain_skipped_row)
                metrics_state["chain_skipped_count"] = metrics_state.get("chain_skipped_count", 0) + 1
                save_json_file(PROGRESS_STATE_FILE, {"metrics": metrics_state, "records": records_state})
                continue

            # =========================================================
            # STAGE 3: TARGETED SEARCH & STRICT ICP QUALIFICATION
            # =========================================================
            try:
                processed_row = process_single_pharmacy(
                    row_dict,
                    search_engine=search_engine,
                    web_verifier=web_verifier,
                    deep_verify=deep_verify
                )
                records_state[p_id] = processed_row
                results_list.append(processed_row)

            except CreditExhaustedException as e:
                logger.error(f"\n[CREDIT GUARD TRIGGERED] {e}")
                quota_stopped = True
                metrics_state["quota_exhausted"] = True
                
                skip_row = row.to_dict()
                skip_row["Status"] = STATUS_SKIPPED
                skip_row["Classification"] = STATUS_SKIPPED
                skip_row["Evidence Snippet"] = "Skipped: Serper.dev API credit quota exhausted."
                records_state[p_id] = skip_row
                results_list.append(skip_row)
                break

            except MaxQueriesReachedException as e:
                logger.warning(f"\n[MAX QUERY LIMIT REACHED] {e}")
                max_limit_stopped = True
                
                skip_row = row.to_dict()
                skip_row["Status"] = STATUS_SKIPPED
                skip_row["Classification"] = STATUS_SKIPPED
                skip_row["Evidence Snippet"] = f"Skipped: Reached max queries limit ({max_queries})."
                records_state[p_id] = skip_row
                results_list.append(skip_row)
                break

            except Exception as e:
                logger.error(f"Error processing pharmacy {p_id}: {e}")
                err_row = row.to_dict()
                err_row["Status"] = STATUS_ERROR
                err_row["Classification"] = STATUS_ERROR
                err_row["Evidence Snippet"] = f"Error: {e}"
                records_state[p_id] = err_row
                results_list.append(err_row)

            # Persist checkpoint after every single pharmacy record
            metrics_state["serper_queries_used"] += search_engine.new_queries_count
            metrics_state["cached_queries_used"] += search_engine.cached_queries_count
            save_json_file(PROGRESS_STATE_FILE, {"metrics": metrics_state, "records": records_state})
            search_engine.save_cache()
            web_verifier.save_cache()

    except KeyboardInterrupt:
        logger.warning("\nExecution halted by user. Saving current progress...")

    finally:
        metrics_state["serper_queries_used"] += search_engine.new_queries_count
        metrics_state["cached_queries_used"] += search_engine.cached_queries_count
        save_json_file(PROGRESS_STATE_FILE, {"metrics": metrics_state, "records": records_state})
        search_engine.save_cache()
        web_verifier.save_cache()

        # Generate Multi-Sheet Excel Output
        out_excel = Path(output_file) if output_file else DEFAULT_OUTPUT_FILE
        export_results_to_excel(results_list, out_excel)

        # Print Metrics
        tier1_count = sum(1 for r in results_list if str(r.get("Classification", "")).lower() == STATUS_TIER_1_SUPPLIER)
        tier2_count = sum(1 for r in results_list if str(r.get("Classification", "")).lower() == STATUS_TIER_2_CLINIC)
        tier3_count = sum(1 for r in results_list if str(r.get("Classification", "")).lower() == STATUS_TIER_3_PRIVATE)
        chain_count = sum(1 for r in results_list if str(r.get("Status", "")).lower() == STATUS_DISCARD_CHAIN)
        institutional_count = sum(1 for r in results_list if str(r.get("Status", "")).lower() == STATUS_SKIPPED_NHS)
        no_target_count = sum(1 for r in results_list if str(r.get("Classification", "")).lower() == STATUS_NO_TARGET)

        print("\n" + "=" * 65)
        print("  UK PRIVATE & AESTHETIC PHARMACY ENRICHMENT SUMMARY")
        print("=" * 65)
        print(f"  Total Processed Records       : {len(results_list)}")
        print(f"  [ICP TIER 1] Aesthetic & B2B  : {tier1_count}")
        print(f"  [ICP TIER 2] Derma & Clinic   : {tier2_count}")
        print(f"  [ICP TIER 3] Private Rx Disp. : {tier3_count}")
        print(f"  [DISCARDED]  Chains Filtered  : {chain_count}")
        print(f"  [DISCARDED]  Institutional    : {institutional_count}")
        print(f"  [STANDARD]   Dispensaries     : {no_target_count}")
        print(f"  New API Queries Made          : {search_engine.new_queries_count}")
        print(f"  Cached Queries Used           : {search_engine.cached_queries_count}")
        print(f"  Excel Output Saved To         : {out_excel}")
        print("=" * 65 + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="UK Pharmacy Aesthetic ICP Enrichment Pipeline")
    parser.add_argument("--file", type=str, default=None, help="Custom input Excel path (.xlsx)")
    parser.add_argument("--output", type=str, default=None, help="Custom output Excel path (.xlsx)")
    parser.add_argument("--sample", type=int, default=None, help="Limit number of rows (e.g. --sample 50)")
    parser.add_argument("--provider", type=str, default=DEFAULT_SEARCH_PROVIDER, choices=["serper", "ddgs"], help="Search backend (serper or ddgs)")
    parser.add_argument("--resume", dest="resume", action="store_true", default=True, help="Resume from existing progress checkpoint (default: True)")
    parser.add_argument("--no-resume", dest="resume", action="store_false", help="Ignore existing progress checkpoint")
    parser.add_argument("--deep-verify", action="store_true", help="Scrape matching pharmacy website pages directly")
    parser.add_argument("--dry-run", action="store_true", help="Preview dataset cleaning and queries without spending API calls")
    parser.add_argument("--max-queries", type=int, default=None, help="Maximum number of new API calls to make")

    args = parser.parse_args()
    run_pipeline(
        input_file=args.file,
        output_file=args.output,
        sample=args.sample,
        provider=args.provider,
        resume=args.resume,
        deep_verify=args.deep_verify,
        dry_run=args.dry_run,
        max_queries=args.max_queries,
    )
