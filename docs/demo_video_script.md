# Demo Video Walkthrough Script (3–4 Minutes)

**Target Audience:** HCLTech Hiring Managers, Data Analyst / BI / SQL / Python Interview Panel  
**Project:** IT Help-Desk Ticket Analysis (Project #27 — Python, Oracle SQL & Power BI)

---

### [0:00 – 0:35] Introduction & Business Problem
- **Hook:** "Enterprise service desks like HCLTech's Managed Services handle thousands of IT incidents weekly. Simply tracking average resolution time on raw exports hides SLA breaches, weekend delays, reopened tickets, and open backlog distortion."
- **Show:** `README.md` & `docs/problem_statement_and_kpis.md`.
- **Explain:** The 4-tier SLA policy (P1 4h 24x7; P2 8h, P3 24h, P4 48h in Mon–Fri 09:00–18:00 business hours).

### [0:35 – 1:30] Data Engineering & Python ETL (`src/etl_cleaning.py`)
- **Show:** `data/raw/helpdesk_tickets_raw.csv` -> `reports/data_quality_report.md`.
- **Walkthrough:**
  - Ingests raw tickets with real-world defects: duplicate IDs, negative resolution times, inconsistent date formats, missing categories, reopened tickets, and unclosed tickets (`closed_at` = NULL).
  - Demonstrates `calculate_business_hours()` accurately excluding Saturday/Sunday and after-hours windows for P2–P4 while keeping P1 on a 24x7 clock.
  - Highlights the **20-Ticket Independent Audit** (`reports/sample_20_ticket_audit.csv`) proving 100% accuracy.

### [1:30 – 2:25] Oracle SQL Warehouse & Analytics (`sql/`)
- **Show:** `sql/01_oracle_ddl.sql`, `sql/03_oracle_sla_queries.sql`, `sql/04_oracle_views_and_plsql.sql`.
- **Highlight SQL skills:**
  - Star-schema DDL with constraints and indexes.
  - Window functions (`RANK()`, `DENSE_RANK()`, `ROUND(AVG(...) OVER (...))`, rolling 7-day breach trends).
  - PL/SQL SLA classification procedure and materialized/reporting views (`VW_SLA_PRIORITY_SUMMARY`, `VW_REOPENED_IMPACT`).
  - Show parity check output confirming Python and SQL produce identical SLA breach % and MTTR.

### [2:25 – 3:30] Power BI / Interactive Dashboard & Insights
- **Show:** `reports/interactive_sla_dashboard.html` (and Power BI `.pbix` build assets in `powerbi/`).
- **Walkthrough:**
  - Executive KPI cards (Total Tickets, Closed %, Business-Hour MTTR, SLA Breach %, Reopen Rate %, Open Backlog).
  - Priority & Category SLA breach breakdown, Weekend vs. Weekday impact, and L1/L2/L3 tier bottleneck view.
  - Conclude with top 3 operational recommendations from `reports/insights_summary.md` (reducing L1 premature closures, tightening P2 Cloud/Network runbooks, and weekend on-call coverage).
