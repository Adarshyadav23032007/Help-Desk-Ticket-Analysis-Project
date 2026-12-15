"""Automated unit & acceptance tests for HCLTech IT Help-Desk Ticket Analysis."""

from __future__ import annotations

import unittest
from datetime import datetime

import pandas as pd

from src.etl_cleaning import clean_and_transform
from src.run_sql_verification import run_sql_parity_check
from src.sla_rules import calculate_business_hours, calculate_calendar_hours, compute_sla_metrics
from src.verify_20_tickets import run_20_ticket_audit


class TestSLARulesAndEdgeCases(unittest.TestCase):
    def test_weekend_span_business_hours_vs_calendar(self):
        # Friday 2026-10-02 17:00 -> Monday 2026-10-05 10:00
        # Business hours: Fri 17:00-18:00 (1h) + Mon 09:00-10:00 (1h) = 2.0h
        created = datetime(2026, 10, 2, 17, 0, 0)
        closed = datetime(2026, 10, 5, 10, 0, 0)
        self.assertEqual(calculate_calendar_hours(created, closed), 65.0)
        self.assertEqual(calculate_business_hours(created, closed), 2.0)

    def test_pure_weekend_ticket_clock_difference(self):
        # Saturday 10:00 -> Sunday 15:00 = 29h calendar, 0h business
        created = datetime(2026, 10, 3, 10, 0, 0)
        closed = datetime(2026, 10, 4, 15, 0, 0)
        p1 = compute_sla_metrics("P1", created, closed, reopen_count=0)
        p2 = compute_sla_metrics("P2", created, closed, reopen_count=0)
        # P1 is 24x7 (target 4h) -> breaches at 29h
        self.assertEqual(p1["effective_sla_hrs"], 29.0)
        self.assertEqual(p1["is_sla_breached"], 1)
        # P2 is Business Hours (target 8h) -> 0h business elapsed, does not breach
        self.assertEqual(p2["business_resolution_hrs"], 0.0)
        self.assertEqual(p2["is_sla_breached"], 0)

    def test_reopened_ticket_penalty_and_breach(self):
        # P2 ticket taking 6.0 business hrs (under 8h target), but reopened twice (+3.0h -> 9.0h) -> breaches
        created = datetime(2026, 10, 5, 9, 0, 0)
        closed = datetime(2026, 10, 5, 15, 0, 0)
        no_reopen = compute_sla_metrics("P2", created, closed, reopen_count=0)
        reopened_2x = compute_sla_metrics("P2", created, closed, reopen_count=2)
        self.assertEqual(no_reopen["is_sla_breached"], 0)
        self.assertEqual(reopened_2x["effective_sla_hrs"], 9.0)
        self.assertEqual(reopened_2x["is_sla_breached"], 1)

    def test_open_ticket_no_close_time(self):
        created = datetime(2026, 10, 5, 9, 0, 0)
        res = compute_sla_metrics("P3", created, None, reopen_count=0)
        self.assertIsNone(res["calendar_resolution_hrs"])
        self.assertIsNone(res["business_resolution_hrs"])
        self.assertIsNone(res["is_sla_breached"])

    def test_etl_cleansing_edge_cases(self):
        sample_raw = pd.DataFrame(
            [
                # Valid closed ticket (DD/MM/YYYY format + padded category)
                {
                    "ticket_id": "T1",
                    "created_at": "05/10/2026 09:00",
                    "first_response_at": "2026-10-05 09:10:00",
                    "closed_at": "05/10/2026 11:00",
                    "status": "Closed",
                    "priority": "P2",
                    "category": "  Network & VPN ",
                    "sub_category": "VPN",
                    "service_line": "Infra",
                    "channel": "Portal",
                    "reopen_count": "0",
                    "agent_id": "AG-1",
                    "agent_name": "Agent 1",
                    "support_tier": "L1",
                    "assignment_group": "SD",
                    "shift_window": "Day",
                    "region": "APAC",
                    "country": "India",
                    "delivery_center": "Noida",
                    "csat_score": "5",
                },
                # Exact duplicate of T1 -> dropped
                {
                    "ticket_id": "T1",
                    "created_at": "05/10/2026 09:00",
                    "first_response_at": "2026-10-05 09:10:00",
                    "closed_at": "05/10/2026 11:00",
                    "status": "Closed",
                    "priority": "P2",
                    "category": "  Network & VPN ",
                    "sub_category": "VPN",
                    "service_line": "Infra",
                    "channel": "Portal",
                    "reopen_count": "0",
                    "agent_id": "AG-1",
                    "agent_name": "Agent 1",
                    "support_tier": "L1",
                    "assignment_group": "SD",
                    "shift_window": "Day",
                    "region": "APAC",
                    "country": "India",
                    "delivery_center": "Noida",
                    "csat_score": "5",
                },
                # Negative duration -> quarantined
                {
                    "ticket_id": "T_NEG",
                    "created_at": "2026-10-05 12:00:00",
                    "first_response_at": "2026-10-05 12:05:00",
                    "closed_at": "2026-10-05 10:00:00",
                    "status": "Closed",
                    "priority": "P3",
                    "category": "Access & IAM",
                    "sub_category": "AD",
                    "service_line": "IAM",
                    "channel": "Email",
                    "reopen_count": "0",
                    "agent_id": "AG-1",
                    "agent_name": "Agent 1",
                    "support_tier": "L1",
                    "assignment_group": "SD",
                    "shift_window": "Day",
                    "region": "APAC",
                    "country": "India",
                    "delivery_center": "Noida",
                    "csat_score": "4",
                },
                # Open ticket with blank close time & missing category
                {
                    "ticket_id": "T_OPEN",
                    "created_at": "2026-11-28 10:00:00",
                    "first_response_at": "2026-11-28 10:15:00",
                    "closed_at": "",
                    "status": "Open",
                    "priority": "P3",
                    "category": "",
                    "sub_category": "",
                    "service_line": "Digital",
                    "channel": "Phone",
                    "reopen_count": "1",
                    "agent_id": "AG-2",
                    "agent_name": "Agent 2",
                    "support_tier": "L2",
                    "assignment_group": "Net",
                    "shift_window": "Day",
                    "region": "EMEA",
                    "country": "UK",
                    "delivery_center": "London",
                    "csat_score": "",
                },
            ]
        )
        clean_df, dq_df, summary = clean_and_transform(sample_raw)
        self.assertEqual(summary["clean_valid_ticket_count"], 2)
        self.assertEqual(summary["closed_ticket_count"], 1)
        self.assertEqual(summary["open_backlog_count"], 1)
        self.assertIn("negative_resolution_duration", summary["dq_issue_breakdown"])
        self.assertIn("exact_duplicate_row", summary["dq_issue_breakdown"])
        self.assertEqual(clean_df.loc[clean_df["ticket_id"] == "T_OPEN", "category"].iloc[0], "Uncategorized")

    def test_end_to_end_reconciliation_and_20_ticket_audit(self):
        parity = run_sql_parity_check()
        self.assertEqual(parity["parity_status"], "PASSED")
        audit_df = run_20_ticket_audit()
        self.assertEqual(len(audit_df), 20)
        self.assertTrue((audit_df["audit_status"] == "MATCH").all())


if __name__ == "__main__":
    unittest.main()
