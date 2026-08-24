from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from src.config import (
    DEFAULT_OUTPUT_FILE,
    STATUS_TIER_1_SUPPLIER,
    STATUS_TIER_2_CLINIC,
    STATUS_TIER_3_PRIVATE,
    STATUS_DISCARD_CHAIN,
    STATUS_DISCARD_INSTITUTIONAL,
    STATUS_SKIPPED_NHS,
    STATUS_NO_TARGET,
    STATUS_ERROR,
    STATUS_SKIPPED,
)
from src.utils import logger

OUTPUT_COLUMNS = [
    "Pharmacy ID",
    "Trading Name",
    "Owner Name",
    "Address",
    "Town",
    "Postcode",
    "Premises Type",
    "Classification",
    "ICP Tier",
    "Confidence Score",
    "Qualification Reason",
    "Aesthetics Detected",
    "Dermatology Detected",
    "Weight Loss Detected",
    "Private Prescriptions Detected",
    "Supply Signals Detected",
    "Matched Aesthetics",
    "Matched Dermatology",
    "Matched Weight Loss",
    "Matched Private Prescriptions",
    "Matched Supply Signals",
    "Identity Score",
    "Name Match",
    "Postcode Match",
    "Town Match",
    "Official Domain",
    "Evidence Title",
    "Evidence Snippet",
    "Evidence URL",
    "Deep Verification",
    "Verification Status",
    "Verification URL",
    "Processed At",
]

DISCARD_COLUMNS = [
    "Pharmacy ID",
    "Trading Name",
    "Owner Name",
    "Address",
    "Town",
    "Postcode",
    "Premises Type",
    "Classification",
    "Qualification Reason",
    "Evidence Snippet",
    "Processed At",
]


def format_row(row: Dict[str, Any], columns: List[str]) -> Dict[str, Any]:
    formatted = {}
    for col in columns:
        formatted[col] = row.get(col, "")
    return formatted


def style_workbook(wb) -> None:
    """Applies professional styling to all sheets in an openpyxl workbook."""
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style="thin", color="E0E0E0"),
        right=Side(style="thin", color="E0E0E0"),
        top=Side(style="thin", color="E0E0E0"),
        bottom=Side(style="thin", color="E0E0E0"),
    )

    for sheet in wb.worksheets:
        for col in sheet.columns:
            max_len = 0
            col_letter = col[0].column_letter
            for cell in col:
                if cell.row == 1:
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                else:
                    cell.border = thin_border
                val_str = str(cell.value or "")
                if len(val_str) > max_len:
                    max_len = len(val_str)
            sheet.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)


def export_results_to_excel(
    results: List[Dict[str, Any]],
    output_file: Optional[Any] = None
) -> Path:
    """Exports processed pharmacy records into strict ICP categorized sheets and separate target files."""
    out_path = Path(output_file) if output_file else DEFAULT_OUTPUT_FILE
    out_path.parent.mkdir(parents=True, exist_ok=True)

    tier1_list = []
    tier2_list = []
    tier3_list = []
    chain_list = []
    institutional_list = []
    standard_list = []
    error_list = []

    for r in results:
        status = str(r.get("Classification", "")).lower()
        run_status = str(r.get("Status", "")).lower()
        icp_tier = str(r.get("ICP Tier", "")).upper()

        if status == STATUS_TIER_1_SUPPLIER or icp_tier == "TIER_1_SUPPLIER":
            tier1_list.append(format_row(r, OUTPUT_COLUMNS))
        elif status == STATUS_TIER_2_CLINIC or icp_tier == "TIER_2_CLINIC":
            tier2_list.append(format_row(r, OUTPUT_COLUMNS))
        elif status == STATUS_TIER_3_PRIVATE or icp_tier == "TIER_3_PRIVATE":
            tier3_list.append(format_row(r, OUTPUT_COLUMNS))
        elif status == STATUS_DISCARD_CHAIN or run_status == STATUS_DISCARD_CHAIN or icp_tier == "DISCARD_CHAIN":
            chain_list.append(format_row(r, DISCARD_COLUMNS))
        elif (
            status in (STATUS_SKIPPED_NHS, STATUS_DISCARD_INSTITUTIONAL)
            or run_status in (STATUS_SKIPPED_NHS, STATUS_DISCARD_INSTITUTIONAL)
            or icp_tier in ("DISCARD_NHS", "DISCARD_INSTITUTIONAL")
        ):
            institutional_list.append(format_row(r, DISCARD_COLUMNS))
        elif run_status in (STATUS_ERROR, STATUS_SKIPPED):
            error_list.append(format_row(r, OUTPUT_COLUMNS))
        else:
            standard_list.append(format_row(r, OUTPUT_COLUMNS))

    df_tier1 = pd.DataFrame(tier1_list)
    df_tier2 = pd.DataFrame(tier2_list)
    df_tier3 = pd.DataFrame(tier3_list)
    df_standard = pd.DataFrame(standard_list)
    df_chains = pd.DataFrame(chain_list)
    df_institutional = pd.DataFrame(institutional_list)
    df_errors = pd.DataFrame(error_list)

    logger.info(
        f"Exporting to Excel: {len(df_tier1)} Tier 1 Hubs, {len(df_tier2)} Tier 2 Clinics, "
        f"{len(df_tier3)} Tier 3 Private Rx, {len(df_standard)} Standard Dispensaries, "
        f"{len(df_chains)} Chains Discarded, {len(df_institutional)} Institutional Skipped"
    )

    # 1. Main Categorized Master Workbook
    try:
        with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
            if not df_tier1.empty:
                df_tier1.to_excel(writer, sheet_name="Tier 1 Aesthetic & B2B Hubs", index=False)
            else:
                pd.DataFrame([{"Message": "No Tier 1 Hubs identified in this batch."}]).to_excel(
                    writer, sheet_name="Tier 1 Aesthetic & B2B Hubs", index=False
                )

            if not df_tier2.empty:
                df_tier2.to_excel(writer, sheet_name="Tier 2 Aesthetic & Clinic", index=False)
            else:
                pd.DataFrame([{"Message": "No Tier 2 Clinics identified in this batch."}]).to_excel(
                    writer, sheet_name="Tier 2 Aesthetic & Clinic", index=False
                )

            if not df_tier3.empty:
                df_tier3.to_excel(writer, sheet_name="Tier 3 Private Rx Dispensary", index=False)
            else:
                pd.DataFrame([{"Message": "No Tier 3 Private Prescriptions identified in this batch."}]).to_excel(
                    writer, sheet_name="Tier 3 Private Rx Dispensary", index=False
                )

            if not df_standard.empty:
                df_standard.to_excel(writer, sheet_name="Standard Community (No ICP)", index=False)
            else:
                pd.DataFrame([{"Message": "No Standard Community records in this batch."}]).to_excel(
                    writer, sheet_name="Standard Community (No ICP)", index=False
                )

            if not df_chains.empty:
                df_chains.to_excel(writer, sheet_name="Chains Discarded", index=False)

            if not df_institutional.empty:
                df_institutional.to_excel(writer, sheet_name="Institutional Skipped", index=False)

            if not df_errors.empty:
                df_errors.to_excel(writer, sheet_name="Errors & Other Skipped", index=False)

            style_workbook(writer.book)

    except PermissionError:
        out_path = out_path.with_name(f"{out_path.stem}_Latest{out_path.suffix}")
        logger.warning(f"Output file was locked. Writing to {out_path.name}")
        with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
            if not df_tier1.empty:
                df_tier1.to_excel(writer, sheet_name="Tier 1 Aesthetic & B2B Hubs", index=False)
            if not df_tier2.empty:
                df_tier2.to_excel(writer, sheet_name="Tier 2 Aesthetic & Clinic", index=False)
            if not df_tier3.empty:
                df_tier3.to_excel(writer, sheet_name="Tier 3 Private Rx Dispensary", index=False)
            if not df_standard.empty:
                df_standard.to_excel(writer, sheet_name="Standard Community (No ICP)", index=False)
            if not df_chains.empty:
                df_chains.to_excel(writer, sheet_name="Chains Discarded", index=False)
            if not df_institutional.empty:
                df_institutional.to_excel(writer, sheet_name="Institutional Skipped", index=False)

    # 2. Standalone Dedicated ICP Leads Files
    # A. All Qualified Targets (Tier 1 + Tier 2 + Tier 3)
    all_qualified_df = pd.concat([df_tier1, df_tier2, df_tier3], ignore_index=True)
    all_targets_file = out_path.parent / "Qualified_Private_And_Aesthetic_Targets.xlsx"
    try:
        if not all_qualified_df.empty:
            all_qualified_df.to_excel(all_targets_file, index=False)
            logger.info(f"Exported {len(all_qualified_df)} Qualified Targets to {all_targets_file}")
    except PermissionError:
        all_targets_file = out_path.parent / "Qualified_Private_And_Aesthetic_Targets_Latest.xlsx"
        if not all_qualified_df.empty:
            all_qualified_df.to_excel(all_targets_file, index=False)

    # B. Separate Individual Tier Files
    tier_files = [
        (df_tier1, out_path.parent / "Tier_1_Aesthetic_B2B_Hubs.xlsx"),
        (df_tier2, out_path.parent / "Tier_2_Aesthetic_Derma_Clinics.xlsx"),
        (df_tier3, out_path.parent / "Tier_3_Private_Prescriptions.xlsx"),
    ]
    for df_tier, tier_file in tier_files:
        try:
            if not df_tier.empty:
                df_tier.to_excel(tier_file, index=False)
                logger.info(f"Exported {len(df_tier)} rows to {tier_file.name}")
        except PermissionError:
            pass

    logger.info(f"Excel report successfully written to {out_path}")
    return out_path
