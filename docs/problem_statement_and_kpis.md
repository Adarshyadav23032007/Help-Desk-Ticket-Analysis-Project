# Problem Statement & KPI Definitions: IT Help-Desk Ticket Analysis (HCLTech Operations)

## 1. Business Context & Problem Statement
Enterprise IT Service Management (ITSM) and Managed Service Desk operations are core pillars of global IT service providers like **HCLTech**. In high-volume enterprise support environments (handling thousands of incidents and service requests monthly across L1, L2, and L3 support tiers), leadership faces three recurring operational challenges:

1. **SLA Breach Visibility & Root Cause:** Overall SLA compliance can appear healthy in aggregate while masking severe breaches in specific priorities (e.g., P1/P2 incidents), support categories (e.g., Cloud Infrastructure, Network/VPN), or shift windows (weekend/after-hours tickets).
2. **Distorted MTTR Metrics from Data Quality Issues:** Raw ITSM exports often contain tickets with no close timestamp (still Open/In-Progress), reopened tickets whose total lifecycle resolution is underestimated, duplicate ticket records, negative durations from timezone/clock skew, and unadjusted weekend hours.
3. **High Reopen Rates & Escalation Bottlenecks:** Tickets reopened after premature closure inflate ticket volume, erode Customer Satisfaction (CSAT), and overload L2/L3 engineering teams.

**Objective:** Build an end-to-end, audit-verified analytics pipeline using **Python**, **Oracle SQL**, and **Power BI** to clean raw ITSM ticket logs, accurately compute calendar and business-hour resolution times, flag SLA breaches, isolate reopened and unclosed backlog tickets, and surface actionable operational insights.

---

## 2. SLA Policy Matrix (Standard Enterprise ITSM)

| Priority | Severity | Business-Hours Resolution Target | Calendar-Hours Target (24x7 P1) | Response Target |
|---|---|---|---|---|
| **P1 - Critical** | Major outage / business-stopping | **4.0 hrs** (24x7 clock) | 4.0 hrs | 15 mins |
| **P2 - High** | Degraded critical service / multi-user | **8.0 hrs** (Business hrs) | 24.0 hrs | 30 mins |
| **P3 - Medium** | Single-user issue / workaround exists | **24.0 hrs** (Business hrs) | 72.0 hrs | 4 hrs |
| **P4 - Low** | Minor request / informational | **48.0 hrs** (Business hrs) | 120.0 hrs | 8 hrs |

> **Business Hours Definition:** Monday–Friday, `09:00` to `18:00` (9 business hours/day). Weekends (Saturday & Sunday) are excluded from business-hour SLA clocks for P2–P4 tickets, while **P1 Critical** operates on a 24x7 support clock.

---

## 3. Formal KPI Definitions

| KPI Name | Formula / Calculation Rule | Scope & Edge-Case Handling |
|---|---|---|
| **Total Valid Tickets** | `COUNT(DISTINCT ticket_id)` after deduplication and invalid-timestamp removal | Excludes exact/ID duplicates; logs rejected anomalies in Data Quality Report |
| **Closed Ticket Rate (%)** | `(Closed Tickets / Total Valid Tickets) * 100` | Closed = status in `('Resolved', 'Closed')` with valid `closed_at >= created_at` |
| **Open Backlog Count** | Count of tickets where `closed_at IS NULL` | Categorized into aging buckets (`0-2d`, `3-7d`, `8-14d`, `15+d`) as of report snapshot date |
| **Calendar MTTR (Hours)** | `AVG((closed_at - created_at) in hours)` | Computed **only** on closed tickets with valid `closed_at` |
| **Business-Hours MTTR (Hours)** | `AVG(business_hours(created_at, closed_at))` | Counts overlap with Mon–Fri 09:00–18:00 for P2–P4; 24x7 elapsed hours for P1 |
| **SLA Breach Rate (%)** | `(Breached Closed Tickets / Total Closed Tickets) * 100` | `is_sla_breached = 1` when `effective_sla_hours > sla_target_hours` |
| **SLA Compliance Rate (%)** | `100 - SLA Breach Rate (%)` | Target benchmark: >= 90% overall, >= 95% for P1/P2 |
| **Reopen Rate (%)** | `(Tickets with reopen_count > 0 / Total Valid Tickets) * 100` | Tracks premature closures; reopened tickets add a `reopen_penalty` or total lifecycle span |
| **First Contact Resolution (FCR %)** | `(Tickets resolved at L1 with reopen_count = 0 / Total Closed Tickets) * 100` | Measures L1 service desk efficiency |
| **Average CSAT Score** | `AVG(csat_score)` on surveyed closed tickets (1–5 scale) | Null CSAT excluded from average (not treated as 0) |

---

## 4. Verification & Acceptance Criteria
1. **Row-Count & Metric Reconciliation:** Raw -> Cleaned -> Oracle/SQL -> Power BI CSV outputs reconcile with zero unexplained row loss.
2. **20-Ticket Manual Audit:** Independent step-by-step calculation of calendar hours, business hours, and SLA breach flag for 20 stratified sample tickets (covering P1–P4, weekend spans, reopened tickets, and open tickets) matches pipeline outputs 100%.
3. **Edge-Case Test Suite:** Automated unit tests pass for reopened tickets, missing close timestamps, weekend boundaries, negative durations, and duplicate ticket IDs.
