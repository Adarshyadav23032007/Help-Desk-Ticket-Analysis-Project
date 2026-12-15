"""Generate a realistic enterprise IT Help-Desk dataset modeled on HCLTech Managed Services.

Includes intentional edge cases and data-quality defects required by the project test plan:
- Reopened tickets (reopen_count = 1..3)
- Unclosed / open backlog tickets (closed_at is NULL)
- Weekend-spanning and Friday-evening tickets
- Duplicate ticket IDs / exact duplicate rows
- Negative durations (closed_at < created_at)
- Missing category / priority values and mixed timestamp formats
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

SEED = 20260727
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_OUTPUT_PATH = PROJECT_ROOT / "data" / "raw" / "helpdesk_tickets_raw.csv"

CATEGORIES = [
    ("Network & VPN", "Cisco VPN / Remote Access", "Infrastructure Services", 0.18),
    ("Access & IAM", "Active Directory / SSO / MFA", "Cybersecurity & IAM", 0.22),
    ("Cloud & Virtualization", "Azure / AWS VM & Storage", "Cloud Native Services", 0.14),
    ("Email & Collaboration", "Microsoft 365 / Teams / Outlook", "Digital Workplace", 0.16),
    ("Enterprise Apps (SAP/ERP)", "SAP S/4HANA & Finance Module", "Application Support", 0.12),
    ("Hardware & Endpoint", "Laptop / OS / BitLocker", "Digital Workplace", 0.10),
    ("Database & Middleware", "Oracle DB / SQL / Tomcat", "Data & Platforms", 0.08),
]

PRIORITIES = [("P1", 0.05), ("P2", 0.18), ("P3", 0.52), ("P4", 0.25)]
CHANNELS = [("ServiceNow Portal", 0.42), ("Email", 0.25), ("Phone / Voice", 0.20), ("Teams ChatBot", 0.13)]

LOCATIONS = [
    ("India", "Noida", "APAC", 0.28),
    ("India", "Chennai", "APAC", 0.22),
    ("India", "Bengaluru", "APAC", 0.15),
    ("USA", "Cary NC", "Americas", 0.15),
    ("UK", "London", "EMEA", 0.12),
    ("Germany", "Munich", "EMEA", 0.08),
]

AGENTS = [
    ("AG-101", "Aarav Sharma", "L1", "Service Desk L1", "Day (09-18)"),
    ("AG-102", "Priya Nair", "L1", "Service Desk L1", "Day (09-18)"),
    ("AG-103", "Rohan Verma", "L1", "Service Desk L1", "Evening (14-23)"),
    ("AG-104", "Sneha Iyer", "L1", "Service Desk L1", "Day (09-18)"),
    ("AG-105", "Vikram Joshi", "L1", "Service Desk L1", "Night (22-07)"),
    ("AG-201", "Ananya Gupta", "L2", "Network & Cloud L2", "Day (09-18)"),
    ("AG-202", "Karthik Reddy", "L2", "IAM & Workplace L2", "Day (09-18)"),
    ("AG-203", "Meera Krishnan", "L2", "App Support L2", "Evening (14-23)"),
    ("AG-204", "Daniel Brooks", "L2", "Network & Cloud L2", "US Shift"),
    ("AG-301", "Siddharth Rao", "L3", "Infra Engineering L3", "Day (09-18)"),
    ("AG-302", "Elena Weber", "L3", "Database & ERP L3", "EMEA Shift"),
    ("AG-303", "Rajesh Kulkarni", "L3", "Cloud SRE L3", "On-Call 24x7"),
]


def _weighted_choice(rng: random.Random, items: List[tuple], weight_idx: int = -1):
    weights = [x[weight_idx] for x in items]
    return rng.choices(items, weights=weights, k=1)[0]


def generate_dataset(n_base: int = 5000, output_path: Path = RAW_OUTPUT_PATH) -> pd.DataFrame:
    rng = random.Random(SEED)
    np_rng = np.random.default_rng(SEED)

    start_window = datetime(2026, 6, 1, 0, 0, 0)
    end_window = datetime(2026, 11, 30, 23, 59, 0)
    total_minutes = int((end_window - start_window).total_seconds() // 60)

    records: List[Dict[str, object]] = []

    for idx in range(1, n_base + 1):
        ticket_id = f"INC{idx:06d}"

        # Bias some tickets toward Friday evenings & weekends to thoroughly test weekend logic
        if idx % 11 == 0:
            # Pick a Friday 16:00-22:00 or Saturday/Sunday timestamp
            base_day = start_window + timedelta(days=rng.randint(0, 175))
            days_to_fri = (4 - base_day.weekday()) % 7
            fri = base_day + timedelta(days=days_to_fri)
            created_at = datetime(fri.year, fri.month, fri.day, rng.randint(15, 23), rng.randint(0, 59))
            if rng.random() < 0.45:
                created_at += timedelta(days=rng.choice([1, 2]))
        else:
            created_at = start_window + timedelta(minutes=rng.randint(0, total_minutes))

        cat_name, sub_cat, service_line, _ = _weighted_choice(rng, CATEGORIES)
        priority = _weighted_choice(rng, PRIORITIES)[0]
        channel = _weighted_choice(rng, CHANNELS)[0]
        country, center, region, _ = _weighted_choice(rng, LOCATIONS)

        # Tier assignment correlates with priority & category
        if priority == "P1" or cat_name in ("Cloud & Virtualization", "Database & Middleware"):
            tier_pool = [a for a in AGENTS if a[2] in ("L2", "L3")]
        elif priority == "P2":
            tier_pool = [a for a in AGENTS if a[2] in ("L1", "L2")]
        else:
            tier_pool = [a for a in AGENTS if a[2] in ("L1", "L1", "L2")]
        agent_id, agent_name, support_tier, assignment_group, shift_window = rng.choice(tier_pool)

        # First response delay in minutes
        resp_scale = {"P1": 9, "P2": 22, "P3": 95, "P4": 180}[priority]
        first_resp_mins = max(2, int(np_rng.gamma(shape=2.0, scale=resp_scale / 2.0)))
        first_response_at = created_at + timedelta(minutes=first_resp_mins)

        # Open / unclosed backlog tickets (~5.8% overall, higher in late Nov)
        is_recent = created_at >= datetime(2026, 11, 22)
        open_prob = 0.28 if is_recent else 0.032
        is_open = rng.random() < open_prob

        # Reopened tickets (~8.5% overall; higher in L1 & Access/Network)
        reopen_prob = 0.12 if support_tier == "L1" else 0.06
        if cat_name in ("Network & VPN", "Enterprise Apps (SAP/ERP)"):
            reopen_prob += 0.03
        reopen_count = 0
        if not is_open and rng.random() < reopen_prob:
            reopen_count = rng.choices([1, 2, 3], weights=[0.74, 0.20, 0.06], k=1)[0]

        if is_open:
            status = rng.choice(["Open", "In Progress", "Pending Vendor", "Awaiting User"])
            closed_at_str = ""
            csat = ""
        else:
            status = rng.choices(["Closed", "Resolved"], weights=[0.78, 0.22], k=1)[0]
            # Realistic resolution duration in calendar hours by priority + category difficulty
            base_mean_hrs = {"P1": 2.9, "P2": 10.5, "P3": 26.0, "P4": 44.0}[priority]
            if cat_name in ("Cloud & Virtualization", "Network & VPN", "Enterprise Apps (SAP/ERP)"):
                base_mean_hrs *= 1.30
            if support_tier == "L3":
                base_mean_hrs *= 1.25
            if reopen_count > 0:
                base_mean_hrs += reopen_count * 11.5

            dur_hrs = max(0.35, float(np_rng.gamma(shape=1.8, scale=base_mean_hrs / 1.8)))
            closed_at = created_at + timedelta(hours=dur_hrs)
            if closed_at > datetime(2026, 12, 1, 17, 50):
                closed_at = datetime(2026, 12, 1, 17, 50)
            if closed_at <= first_response_at:
                closed_at = first_response_at + timedelta(minutes=15)

            # Mix timestamp formatting occasionally (DD/MM/YYYY HH:MM) to test ETL parser
            if idx % 37 == 0:
                closed_at_str = closed_at.strftime("%d/%m/%Y %H:%M")
            else:
                closed_at_str = closed_at.strftime("%Y-%m-%d %H:%M:%S")

            # CSAT surveyed for ~68% of closed tickets; drops on reopened or long tickets
            if rng.random() < 0.68:
                base_csat = 4.6 - (0.7 * reopen_count) - (0.5 if dur_hrs > 48 else 0.0)
                csat = str(int(min(5, max(1, round(base_csat + rng.uniform(-0.8, 0.6))))))
            else:
                csat = ""

        # Mix created_at format & add whitespace on some rows for DQ testing
        created_str = (
            created_at.strftime("%d/%m/%Y %H:%M") if idx % 43 == 0 else created_at.strftime("%Y-%m-%d %H:%M:%S")
        )
        cat_out = f"  {cat_name} " if idx % 53 == 0 else cat_name

        records.append(
            {
                "ticket_id": ticket_id,
                "created_at": created_str,
                "first_response_at": first_response_at.strftime("%Y-%m-%d %H:%M:%S"),
                "closed_at": closed_at_str,
                "status": status,
                "priority": priority,
                "category": cat_out,
                "sub_category": sub_cat,
                "service_line": service_line,
                "channel": channel,
                "reopen_count": reopen_count,
                "agent_id": agent_id,
                "agent_name": agent_name,
                "support_tier": support_tier,
                "assignment_group": assignment_group,
                "shift_window": shift_window,
                "region": region,
                "country": country,
                "delivery_center": center,
                "csat_score": csat,
            }
        )

    # Inject controlled Data Quality anomalies (120 rows) so DQ pipeline & tests catch them cleanly
    dq_rows: List[Dict[str, object]] = []

    # 1. Exact duplicate rows (35)
    for i in range(35):
        dq_rows.append(dict(records[i * 15]))

    # 2. Duplicate ticket_id with slightly later close timestamp (20) -> keep latest in ETL
    for i in range(20):
        dup = dict(records[200 + i * 10])
        if dup["closed_at"]:
            try:
                dt = datetime.strptime(str(dup["closed_at"]), "%Y-%m-%d %H:%M:%S") + timedelta(minutes=25)
                dup["closed_at"] = dt.strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                pass
        dq_rows.append(dup)

    # 3. Negative resolution time: closed_at < created_at (25)
    for i in range(25):
        bad = dict(records[400 + i * 7])
        c_dt = datetime(2026, 9, 10, 14, 0, 0)
        bad["ticket_id"] = f"INC99{i:04d}"
        bad["created_at"] = c_dt.strftime("%Y-%m-%d %H:%M:%S")
        bad["closed_at"] = (c_dt - timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S")
        bad["status"] = "Closed"
        dq_rows.append(bad)

    # 4. Missing priority or missing category (40)
    for i in range(20):
        missing_p = dict(records[700 + i * 5])
        missing_p["ticket_id"] = f"INC98{i:04d}"
        missing_p["priority"] = ""
        dq_rows.append(missing_p)

    for i in range(20):
        missing_c = dict(records[900 + i * 5])
        missing_c["ticket_id"] = f"INC97{i:04d}"
        missing_c["category"] = ""
        dq_rows.append(missing_c)

    all_records = records + dq_rows
    df = pd.DataFrame(all_records)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"Generated raw dataset: {output_path} ({len(df)} rows)")
    return df


if __name__ == "__main__":
    generate_dataset()
