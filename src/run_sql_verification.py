"""Verify exact analytical parity between Python pandas outputs and SQL queries."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict, Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STAR_DIR = PROJECT_ROOT / "data" / "processed" / "star_schema"
REPORTS_DIR = PROJECT_ROOT / "reports"


def load_sqlite_warehouse(conn: sqlite3.Connection) -> None:
    """Load Star Schema CSVs into SQLite for local ANSI-SQL parity verification."""
    for tbl in ["dim_date", "dim_priority", "dim_category", "dim_agent", "dim_location", "fact_tickets"]:
        df = pd.read_csv(STAR_DIR / f"{tbl}.csv")
        df.to_sql(tbl, conn, if_exists="replace", index=False)


def run_sql_parity_check() -> Dict[str, Any]:
    conn = sqlite3.connect(":memory:")
    load_sqlite_warehouse(conn)

    headline_sql = """
    SELECT
        COUNT(*) AS total_valid_tickets,
        SUM(CASE WHEN is_open_backlog = 0 THEN 1 ELSE 0 END) AS closed_tickets,
        SUM(CASE WHEN is_open_backlog = 1 THEN 1 ELSE 0 END) AS open_backlog_tickets,
        ROUND(100.0 * SUM(is_reopened) / COUNT(*), 2) AS reopen_rate_pct,
        ROUND(AVG(CASE WHEN is_open_backlog = 0 THEN calendar_resolution_hrs END), 2) AS avg_calendar_mttr_hrs,
        ROUND(AVG(CASE WHEN is_open_backlog = 0 THEN business_resolution_hrs END), 2) AS avg_business_mttr_hrs,
        ROUND(AVG(CASE WHEN is_open_backlog = 0 THEN effective_sla_hrs END), 2) AS avg_effective_sla_hrs,
        SUM(CASE WHEN is_open_backlog = 0 AND is_sla_breached = 1 THEN 1 ELSE 0 END) AS sla_breached_tickets,
        ROUND(
            100.0 * SUM(CASE WHEN is_open_backlog = 0 AND is_sla_breached = 1 THEN 1 ELSE 0 END)
            / NULLIF(SUM(CASE WHEN is_open_backlog = 0 THEN 1 ELSE 0 END), 0),
            2
        ) AS sla_breach_pct,
        ROUND(AVG(csat_score), 2) AS avg_csat_score
    FROM fact_tickets;
    """
    sql_headline = pd.read_sql_query(headline_sql, conn).iloc[0].to_dict()

    prio_sql = """
    SELECT
        p.priority_code,
        COUNT(*) AS total_tickets,
        SUM(CASE WHEN f.is_open_backlog = 0 THEN 1 ELSE 0 END) AS closed_tickets,
        ROUND(AVG(CASE WHEN f.is_open_backlog = 0 THEN f.effective_sla_hrs END), 2) AS avg_eff_sla_hrs,
        ROUND(
            100.0 * SUM(CASE WHEN f.is_open_backlog = 0 AND f.is_sla_breached = 1 THEN 1 ELSE 0 END)
            / NULLIF(SUM(CASE WHEN f.is_open_backlog = 0 THEN 1 ELSE 0 END), 0),
            2
        ) AS breach_rate_pct
    FROM fact_tickets f
    JOIN dim_priority p ON f.priority_key = p.priority_key
    GROUP BY p.priority_code, p.severity_rank
    ORDER BY p.severity_rank;
    """
    sql_prio = pd.read_sql_query(prio_sql, conn)

    # Compare directly against Python pandas computation on clean CSV
    clean_df = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "helpdesk_tickets_clean.csv")
    closed = clean_df[clean_df["is_open_backlog"] == 0]

    py_headline = {
        "total_valid_tickets": int(len(clean_df)),
        "closed_tickets": int(len(closed)),
        "open_backlog_tickets": int((clean_df["is_open_backlog"] == 1).sum()),
        "reopen_rate_pct": round(100.0 * clean_df["is_reopened"].sum() / len(clean_df), 2),
        "avg_calendar_mttr_hrs": round(float(closed["calendar_resolution_hrs"].mean()), 2),
        "avg_business_mttr_hrs": round(float(closed["business_resolution_hrs"].mean()), 2),
        "avg_effective_sla_hrs": round(float(closed["effective_sla_hrs"].mean()), 2),
        "sla_breached_tickets": int(closed["is_sla_breached"].sum()),
        "sla_breach_pct": round(100.0 * closed["is_sla_breached"].sum() / len(closed), 2),
        "avg_csat_score": round(float(closed["csat_score"].dropna().mean()), 2),
    }

    for k, v in py_headline.items():
        sql_val = sql_headline[k]
        if isinstance(v, float):
            assert abs(v - float(sql_val)) < 1e-6, f"Mismatch on {k}: py={v} vs sql={sql_val}"
        else:
            assert int(v) == int(sql_val), f"Mismatch on {k}: py={v} vs sql={sql_val}"

    py_prio = (
        clean_df.groupby("priority")
        .agg(
            total_tickets=("ticket_id", "count"),
            closed_tickets=("is_open_backlog", lambda s: int((s == 0).sum())),
        )
        .reset_index()
    )
    closed_prio = (
        closed.groupby("priority")
        .agg(
            avg_eff_sla_hrs=("effective_sla_hrs", lambda s: round(float(s.mean()), 2)),
            breach_rate_pct=("is_sla_breached", lambda s: round(100.0 * float(s.mean()), 2)),
        )
        .reset_index()
    )
    py_prio = py_prio.merge(closed_prio, on="priority")

    for _, row in sql_prio.iterrows():
        match = py_prio[py_prio["priority"] == row["priority_code"]].iloc[0]
        assert int(row["total_tickets"]) == int(match["total_tickets"])
        assert int(row["closed_tickets"]) == int(match["closed_tickets"])
        assert abs(float(row["avg_eff_sla_hrs"]) - float(match["avg_eff_sla_hrs"])) < 1e-6
        assert abs(float(row["breach_rate_pct"]) - float(match["breach_rate_pct"])) < 1e-6

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    result = {
        "parity_status": "PASSED",
        "headline_reconciled": py_headline,
        "priority_reconciled": sql_prio.to_dict(orient="records"),
    }
    (REPORTS_DIR / "sql_python_parity.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    conn.close()
    print("SQL vs Python parity check PASSED:", json.dumps(py_headline))
    return result


if __name__ == "__main__":
    run_sql_parity_check()
