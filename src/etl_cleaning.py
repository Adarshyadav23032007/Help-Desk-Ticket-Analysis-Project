"""ETL cleaning, data-quality auditing, SLA calculation, and Star Schema export."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from src.sla_rules import SLA_POLICY, SNAPSHOT_DATE, compute_sla_metrics

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = PROJECT_ROOT / "data" / "raw" / "helpdesk_tickets_raw.csv"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
STAR_DIR = PROCESSED_DIR / "star_schema"
REPORTS_DIR = PROJECT_ROOT / "reports"

DATE_FORMATS = ("%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M", "%d-%m-%Y %H:%M:%S")


def parse_timestamp(val: object) -> Optional[datetime]:
    """Parse mixed ITSM timestamp strings into datetime, returning None for blanks."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    text = str(val).strip()
    if not text or text.lower() in ("nan", "nat", "none", "null"):
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ValueError(f"Unrecognized timestamp format: {text!r}")


def _aging_bucket(days: float) -> str:
    if days <= 2:
        return "0-2 Days"
    if days <= 7:
        return "3-7 Days"
    if days <= 14:
        return "8-14 Days"
    return "15+ Days"


def clean_and_transform(raw_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, object]]:
    """Clean raw ITSM ticket DataFrame, log anomalies, and compute SLA features."""
    dq_issues: List[Dict[str, object]] = []
    raw_count = len(raw_df)

    df = raw_df.copy()
    for col in ["ticket_id", "status", "priority", "category", "sub_category", "service_line", "channel", "region", "country", "delivery_center"]:
        if col in df.columns:
            df[col] = df[col].fillna("").astype(str).str.strip()

    # 1. Exact duplicate rows
    exact_dup_mask = df.duplicated(keep="first")
    for _, row in df[exact_dup_mask].iterrows():
        dq_issues.append({"ticket_id": row["ticket_id"], "issue_type": "exact_duplicate_row", "action": "dropped"})
    df = df[~exact_dup_mask].copy()

    # 2. Parse timestamps
    df["created_dt"] = df["created_at"].apply(parse_timestamp)
    df["first_response_dt"] = df["first_response_at"].apply(parse_timestamp)
    df["closed_dt"] = df["closed_at"].apply(parse_timestamp)

    # 3. Duplicate ticket_ids -> keep latest closed_dt (or last occurrence)
    df = df.sort_values(by=["ticket_id", "closed_dt"], ascending=[True, True], na_position="first")
    id_dup_mask = df.duplicated(subset=["ticket_id"], keep="last")
    for _, row in df[id_dup_mask].iterrows():
        dq_issues.append({"ticket_id": row["ticket_id"], "issue_type": "duplicate_ticket_id", "action": "kept_latest_record"})
    df = df[~id_dup_mask].copy()

    # 4. Missing mandatory priority -> reject to DQ log (cannot assign SLA policy)
    missing_prio = ~df["priority"].isin(SLA_POLICY.keys())
    for _, row in df[missing_prio].iterrows():
        dq_issues.append({"ticket_id": row["ticket_id"], "issue_type": "missing_or_invalid_priority", "action": "quarantined"})
    df = df[~missing_prio].copy()

    # 5. Missing category -> impute 'Uncategorized' and log warning
    missing_cat = df["category"] == ""
    for _, row in df[missing_cat].iterrows():
        dq_issues.append({"ticket_id": row["ticket_id"], "issue_type": "missing_category", "action": "imputed_uncategorized"})
    df.loc[missing_cat, "category"] = "Uncategorized"
    df.loc[missing_cat, "sub_category"] = "General / Unassigned"

    # 6. Negative resolution time (closed_dt < created_dt) -> quarantine
    neg_mask = df["closed_dt"].notna() & (df["closed_dt"] < df["created_dt"])
    for _, row in df[neg_mask].iterrows():
        dq_issues.append({"ticket_id": row["ticket_id"], "issue_type": "negative_resolution_duration", "action": "quarantined"})
    df = df[~neg_mask].copy()

    # 7. Compute SLA metrics row-by-row using shared SLA rules
    sla_rows = []
    for _, row in df.iterrows():
        reopen_cnt = int(pd.to_numeric(row["reopen_count"], errors="coerce") or 0)
        created_py = row["created_dt"].to_pydatetime()
        closed_py = None if pd.isna(row["closed_dt"]) else row["closed_dt"].to_pydatetime()
        res = compute_sla_metrics(
            priority=row["priority"],
            created_at=created_py,
            closed_at=closed_py,
            reopen_count=reopen_cnt,
        )
        first_resp_mins = (
            round((row["first_response_dt"].to_pydatetime() - created_py).total_seconds() / 60.0, 2)
            if pd.notna(row["first_response_dt"])
            else None
        )
        is_open = 1 if closed_py is None else 0
        backlog_age_days = round((SNAPSHOT_DATE - created_py).total_seconds() / 86400.0, 2) if is_open else None
        aging_bucket = _aging_bucket(backlog_age_days) if backlog_age_days is not None else "Closed"

        is_reopened = 1 if reopen_cnt > 0 else 0
        fcr_flag = 1 if (not is_open and row["support_tier"] == "L1" and reopen_cnt == 0) else 0
        created_is_weekend = 1 if row["created_dt"].weekday() >= 5 else 0
        csat_val = pd.to_numeric(row["csat_score"], errors="coerce")

        sla_rows.append(
            {
                **res,
                "reopen_count_clean": reopen_cnt,
                "is_reopened": is_reopened,
                "is_open_backlog": is_open,
                "backlog_age_days": backlog_age_days,
                "backlog_aging_bucket": aging_bucket,
                "first_response_mins": first_resp_mins,
                "fcr_flag": fcr_flag,
                "created_is_weekend": created_is_weekend,
                "created_day_name": row["created_dt"].strftime("%A"),
                "created_year_month": row["created_dt"].strftime("%Y-%m"),
                "csat_score_clean": None if pd.isna(csat_val) else float(csat_val),
            }
        )

    sla_df = pd.DataFrame(sla_rows, index=df.index)
    clean_df = pd.concat([df.reset_index(drop=True), sla_df.reset_index(drop=True)], axis=1)

    # Standardize formatted timestamps for CSV / SQL export
    clean_df["created_at"] = clean_df["created_dt"].dt.strftime("%Y-%m-%d %H:%M:%S")
    clean_df["first_response_at"] = clean_df["first_response_dt"].dt.strftime("%Y-%m-%d %H:%M:%S")
    clean_df["closed_at"] = clean_df["closed_dt"].apply(lambda x: x.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(x) else "")
    clean_df["reopen_count"] = clean_df["reopen_count_clean"]
    clean_df["csat_score"] = clean_df["csat_score_clean"]

    dq_df = pd.DataFrame(dq_issues)
    issue_breakdown = dq_df["issue_type"].value_counts().to_dict() if not dq_df.empty else {}

    dq_summary = {
        "raw_row_count": raw_count,
        "clean_valid_ticket_count": int(len(clean_df)),
        "closed_ticket_count": int((clean_df["is_open_backlog"] == 0).sum()),
        "open_backlog_count": int((clean_df["is_open_backlog"] == 1).sum()),
        "reopened_ticket_count": int((clean_df["is_reopened"] == 1).sum()),
        "total_dq_events_logged": int(len(dq_df)),
        "dq_issue_breakdown": {k: int(v) for k, v in issue_breakdown.items()},
    }

    return clean_df, dq_df, dq_summary


def export_star_schema(clean_df: pd.DataFrame, star_dir: Path = STAR_DIR) -> None:
    """Export normalized Star Schema tables ready for Oracle SQL & Power BI Desktop."""
    star_dir.mkdir(parents=True, exist_ok=True)

    # dim_priority
    dim_priority = pd.DataFrame(
        [
            {
                "priority_key": v["priority_key"],
                "priority_code": k,
                "priority_label": v["priority_label"],
                "sla_target_hrs": v["sla_target_hrs"],
                "clock_type": v["clock_type"],
                "severity_rank": v["severity_rank"],
            }
            for k, v in SLA_POLICY.items()
        ]
    )
    dim_priority.to_csv(star_dir / "dim_priority.csv", index=False)

    # dim_category
    dim_category = (
        clean_df[["category", "sub_category", "service_line"]]
        .drop_duplicates()
        .sort_values(["category", "sub_category"])
        .reset_index(drop=True)
    )
    dim_category.insert(0, "category_key", range(1, len(dim_category) + 1))
    dim_category.to_csv(star_dir / "dim_category.csv", index=False)

    # dim_agent
    dim_agent = (
        clean_df[["agent_id", "agent_name", "support_tier", "assignment_group", "shift_window"]]
        .drop_duplicates()
        .sort_values("agent_id")
        .reset_index(drop=True)
    )
    dim_agent.insert(0, "agent_key", range(1, len(dim_agent) + 1))
    dim_agent.to_csv(star_dir / "dim_agent.csv", index=False)

    # dim_location
    dim_location = (
        clean_df[["region", "country", "delivery_center"]]
        .drop_duplicates()
        .sort_values(["region", "country", "delivery_center"])
        .reset_index(drop=True)
    )
    dim_location.insert(0, "location_key", range(1, len(dim_location) + 1))
    dim_location.to_csv(star_dir / "dim_location.csv", index=False)

    # dim_date covering full range
    all_dates = pd.date_range("2026-06-01", "2026-12-05", freq="D")
    dim_date = pd.DataFrame(
        {
            "date_key": all_dates.strftime("%Y%m%d").astype(int),
            "full_date": all_dates.strftime("%Y-%m-%d"),
            "year_num": all_dates.year,
            "quarter_num": all_dates.quarter,
            "month_num": all_dates.month,
            "month_name": all_dates.strftime("%b"),
            "year_month": all_dates.strftime("%Y-%m"),
            "day_of_week": all_dates.weekday + 1,
            "day_name": all_dates.strftime("%A"),
            "is_weekend": (all_dates.weekday >= 5).astype(int),
        }
    )
    dim_date.to_csv(star_dir / "dim_date.csv", index=False)

    # Build fact_tickets with surrogate foreign keys
    fact = clean_df.merge(dim_priority[["priority_key", "priority_code"]], left_on="priority", right_on="priority_code", how="left")
    fact = fact.merge(dim_category, on=["category", "sub_category", "service_line"], how="left")
    fact = fact.merge(dim_agent[["agent_key", "agent_id"]], on="agent_id", how="left")
    fact = fact.merge(dim_location, on=["region", "country", "delivery_center"], how="left")
    fact["created_date_key"] = fact["created_dt"].dt.strftime("%Y%m%d").astype(int)
    fact["closed_date_key"] = fact["closed_dt"].apply(lambda x: int(x.strftime("%Y%m%d")) if pd.notna(x) else None)

    fact_cols = [
        "ticket_id",
        "created_date_key",
        "closed_date_key",
        "priority_key",
        "category_key",
        "agent_key",
        "location_key",
        "created_at",
        "first_response_at",
        "closed_at",
        "status",
        "channel",
        "reopen_count",
        "is_reopened",
        "is_open_backlog",
        "backlog_age_days",
        "backlog_aging_bucket",
        "calendar_resolution_hrs",
        "business_resolution_hrs",
        "effective_sla_hrs",
        "sla_target_hrs",
        "is_sla_breached",
        "first_response_mins",
        "fcr_flag",
        "created_is_weekend",
        "csat_score",
    ]
    fact[fact_cols].to_csv(star_dir / "fact_tickets.csv", index=False)


def write_dq_report(dq_summary: Dict[str, object], dq_df: pd.DataFrame, out_md: Path) -> None:
    """Write human-readable Data Quality Report."""
    lines = [
        "# Data Quality Audit Report",
        "",
        "## 1. Pipeline Row-Count Reconciliation",
        f"- **Raw CSV Input Rows:** {dq_summary['raw_row_count']:,}",
        f"- **Clean Valid Tickets Exported:** {dq_summary['clean_valid_ticket_count']:,}",
        f"- **Closed / Resolved Tickets (Used in MTTR & SLA %):** {dq_summary['closed_ticket_count']:,}",
        f"- **Open / Unclosed Backlog Tickets (`closed_at` NULL):** {dq_summary['open_backlog_count']:,}",
        f"- **Reopened Tickets (`reopen_count > 0`):** {dq_summary['reopened_ticket_count']:,}",
        f"- **Total Data Quality Events Logged:** {dq_summary['total_dq_events_logged']:,}",
        "",
        "## 2. Anomaly Breakdown & Remediation Actions",
        "| Issue Type | Count | Remediation Action |",
        "|---|---:|---|",
    ]
    action_map = (
        dq_df.groupby("issue_type")["action"].first().to_dict() if not dq_df.empty else {}
    )
    for issue, cnt in dq_summary["dq_issue_breakdown"].items():
        lines.append(f"| `{issue}` | {cnt} | `{action_map.get(issue, '')}` |")

    lines.extend(
        [
            "",
            "## 3. Edge-Case Verification Rules Applied",
            "1. **Tickets with No Close Time:** Preserved in `fact_tickets` with `is_open_backlog = 1` and `effective_sla_hrs = NULL` so they never bias closed-ticket MTTR averages.",
            "2. **Reopened Tickets:** Tracked via `reopen_count`, `is_reopened`, and `1.5 hrs/reopen` rework audit penalty in `effective_sla_hrs`.",
            "3. **Weekend & After-Hours Tickets:** P2–P4 tickets exclude Saturday/Sunday and non-business hours (`18:00–09:00`); P1 Critical tickets are measured 24x7.",
            "4. **Mixed Timestamp Formats & Whitespace:** Standardized both `YYYY-MM-DD HH:MM:SS` and `DD/MM/YYYY HH:MM` inputs and trimmed padded strings.",
        ]
    )
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines), encoding="utf-8")


def run_etl() -> pd.DataFrame:
    raw_df = pd.read_csv(RAW_PATH, dtype=str, keep_default_na=False)
    clean_df, dq_df, dq_summary = clean_and_transform(raw_df)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # Drop datetime helper objects before saving flat clean CSV
    export_df = clean_df.drop(columns=["created_dt", "first_response_dt", "closed_dt", "reopen_count_clean", "csat_score_clean"])
    export_df.to_csv(PROCESSED_DIR / "helpdesk_tickets_clean.csv", index=False)
    dq_df.to_csv(PROCESSED_DIR / "dq_exceptions.csv", index=False)
    export_star_schema(clean_df, STAR_DIR)

    (REPORTS_DIR / "data_quality_summary.json").write_text(json.dumps(dq_summary, indent=2), encoding="utf-8")
    write_dq_report(dq_summary, dq_df, REPORTS_DIR / "data_quality_report.md")
    print("ETL completed:", json.dumps(dq_summary))
    return clean_df


if __name__ == "__main__":
    run_etl()
