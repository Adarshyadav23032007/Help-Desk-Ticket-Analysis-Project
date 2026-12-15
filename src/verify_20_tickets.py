"""Independent 20-ticket stratified audit verifying resolution time & SLA breach flags."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLEAN_PATH = PROJECT_ROOT / "data" / "processed" / "helpdesk_tickets_clean.csv"
REPORTS_DIR = PROJECT_ROOT / "reports"


def independent_minute_by_minute_business_hours(start_dt: datetime, end_dt: Optional[datetime]) -> Optional[float]:
    """Brute-force 1-minute step counter as an independent oracle against O(1) business_hours logic."""
    if end_dt is None:
        return None
    cur = start_dt
    business_secs = 0
    while cur < end_dt:
        nxt = min(end_dt, cur + timedelta(minutes=1))
        if cur.weekday() < 5 and 9 <= cur.hour < 18:
            # Handle boundary if nxt crosses 18:00 within same minute step
            if cur.hour == 17 and nxt.hour == 18 and nxt.minute == 0:
                business_secs += (nxt - cur).total_seconds()
            elif nxt.hour < 18 or (nxt.hour == 18 and nxt.minute == 0 and nxt.second == 0):
                business_secs += (nxt - cur).total_seconds()
            else:
                cap = cur.replace(hour=18, minute=0, second=0, microsecond=0)
                if cap > cur:
                    business_secs += (cap - cur).total_seconds()
        cur = nxt
    return round(business_secs / 3600.0, 4)


def run_20_ticket_audit() -> pd.DataFrame:
    df = pd.read_csv(CLEAN_PATH, dtype={"closed_at": str})

    # Select 20 stratified disjoint tickets across all key scenarios:
    # 3 P1 closed, 4 P2 closed, 4 P3 closed, 3 P4 closed, 3 weekend-created closed, 2 reopened closed, 1 open ticket
    picked_ids = set()

    def pick(mask, n):
        sub = df[mask & (~df["ticket_id"].isin(picked_ids))].head(n)
        picked_ids.update(sub["ticket_id"].tolist())
        return sub

    p1 = pick((df["priority"] == "P1") & (df["is_open_backlog"] == 0), 3)
    p2 = pick((df["priority"] == "P2") & (df["is_open_backlog"] == 0) & (df["created_is_weekend"] == 0), 4)
    p3 = pick((df["priority"] == "P3") & (df["is_open_backlog"] == 0) & (df["is_reopened"] == 0), 4)
    p4 = pick((df["priority"] == "P4") & (df["is_open_backlog"] == 0), 3)
    wknd = pick((df["created_is_weekend"] == 1) & (df["is_open_backlog"] == 0), 3)
    reopen = pick((df["is_reopened"] == 1) & (df["is_open_backlog"] == 0), 2)
    open_t = pick(df["is_open_backlog"] == 1, 1)

    sample = pd.concat([p1, p2, p3, p4, wknd, reopen, open_t]).copy()
    assert len(sample) == 20, f"Expected 20 sample tickets, got {len(sample)}"

    audit_rows = []
    for _, r in sample.iterrows():
        c_dt = datetime.strptime(r["created_at"], "%Y-%m-%d %H:%M:%S")
        cl_str = "" if pd.isna(r["closed_at"]) else str(r["closed_at"]).strip()
        cl_dt = datetime.strptime(cl_str, "%Y-%m-%d %H:%M:%S") if cl_str else None

        if cl_dt is None:
            ind_cal = None
            ind_bus = None
            ind_eff = None
            ind_breach = None
            match_ok = pd.isna(r["calendar_resolution_hrs"]) and pd.isna(r["is_sla_breached"])
        else:
            ind_cal = round((cl_dt - c_dt).total_seconds() / 3600.0, 4)
            ind_bus = independent_minute_by_minute_business_hours(c_dt, cl_dt)
            base = ind_cal if r["priority"] == "P1" else ind_bus
            ind_eff = round(base + int(r["reopen_count"]) * 1.5, 4)
            ind_breach = 1 if ind_eff > float(r["sla_target_hrs"]) else 0

            match_ok = (
                abs(ind_cal - float(r["calendar_resolution_hrs"])) < 0.01
                and abs(ind_bus - float(r["business_resolution_hrs"])) < 0.05
                and abs(ind_eff - float(r["effective_sla_hrs"])) < 0.05
                and ind_breach == int(r["is_sla_breached"])
            )

        assert match_ok, f"20-ticket audit mismatch for {r['ticket_id']}"

        audit_rows.append(
            {
                "ticket_id": r["ticket_id"],
                "priority": r["priority"],
                "category": r["category"],
                "created_at": r["created_at"],
                "closed_at": cl_str or "NULL (Open)",
                "created_is_weekend": int(r["created_is_weekend"]),
                "reopen_count": int(r["reopen_count"]),
                "pipeline_cal_hrs": None if cl_dt is None else round(float(r["calendar_resolution_hrs"]), 2),
                "manual_cal_hrs": None if ind_cal is None else round(ind_cal, 2),
                "pipeline_bus_hrs": None if cl_dt is None else round(float(r["business_resolution_hrs"]), 2),
                "manual_bus_hrs": None if ind_bus is None else round(ind_bus, 2),
                "sla_target_hrs": float(r["sla_target_hrs"]),
                "pipeline_breach": None if cl_dt is None else int(r["is_sla_breached"]),
                "manual_breach": ind_breach,
                "audit_status": "MATCH",
            }
        )

    audit_df = pd.DataFrame(audit_rows)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    audit_df.to_csv(REPORTS_DIR / "sample_20_ticket_audit.csv", index=False)

    md_lines = [
        "# 20-Ticket Independent Resolution Time & SLA Audit",
        "",
        "Every ticket below was independently checked using a brute-force minute-by-minute business-hours counter (`Mon–Fri 09:00–18:00`) and verified against the ETL pipeline outputs.",
        "",
        "| Ticket ID | Priority | Weekend? | Reopens | Pipeline Cal (h) | Manual Cal (h) | Pipeline Bus (h) | Manual Bus (h) | Target (h) | Breach | Status |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for _, row in audit_df.iterrows():
        md_lines.append(
            f"| {row['ticket_id']} | {row['priority']} | {row['created_is_weekend']} | {row['reopen_count']} | "
            f"{row['pipeline_cal_hrs']} | {row['manual_cal_hrs']} | {row['pipeline_bus_hrs']} | {row['manual_bus_hrs']} | "
            f"{row['sla_target_hrs']} | {row['manual_breach']} | **{row['audit_status']}** |"
        )
    (REPORTS_DIR / "sample_20_ticket_audit.md").write_text("\n".join(md_lines), encoding="utf-8")
    print("20-Ticket Audit PASSED (20/20 MATCH)")
    return audit_df


if __name__ == "__main__":
    run_20_ticket_audit()
