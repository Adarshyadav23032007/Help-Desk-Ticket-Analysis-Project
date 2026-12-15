# IT Help-Desk Ticket Analysis & SLA Compliance Dashboard (HCLTech Operations)

An industry-grade **Python + Oracle SQL + Power BI** analytics project tailored for **HCLTech Managed IT Services & Service Desk Operations** (Project #27). It ingests raw enterprise ITSM ticket logs, audits and cleans data-quality anomalies, computes **24x7 and Mon–Fri business-hour SLA compliance**, separates open backlog from closed MTTR, reconciles Python and SQL metrics to 100% parity, and delivers an interactive SLA dashboard alongside Power BI build assets.

---

## Key Results (Verified Across 5,020 Clean Tickets)
- **Raw -> Clean Reconciliation:** `5,120` raw rows -> `5,020` valid tickets (`4,783` closed, `237` open backlog), with `120` data-quality events logged (`37` exact duplicates, `18` duplicate ticket IDs, `25` negative durations, `20` missing priorities, `20` missing categories).
- **SLA Performance:** **8.89% SLA Breach Rate** (**91.11% SLA Compliance**).
- **Resolution Time (MTTR):** `32.10 hrs` Calendar MTTR vs. `8.29 hrs` Business-Hours MTTR (`8.66 hrs` Effective SLA MTTR).
- **Reopen & CSAT Impact:** `9.60%` Reopen Rate (`482` tickets); **L1 First Contact Resolution (FCR): `36.48%`**; **Avg CSAT: `4.29 / 5.0`**.
- **Independent Verification:** **20/20** stratified sample tickets matched a brute-force minute-by-minute verification oracle, and SQL queries matched Python outputs with zero discrepancy.

---

## Project Architecture & Deliverables

| Deliverable | Path | Description |
|---|---|---|
| Problem Statement & KPIs | `docs/problem_statement_and_kpis.md` | Enterprise ITSM context, P1–P4 SLA matrix, and formal KPI formulas |
| Star Schema & ER Diagram | `docs/star_schema_diagram.md` | Mermaid ER diagram (`FACT_TICKETS` + 5 dimensions) |
| Demo Video Walkthrough Script | `docs/demo_video_script.md` | 3–4 minute HCLTech interview presentation script |
| Python ETL & SLA Engine | `src/sla_rules.py`, `src/etl_cleaning.py` | Timestamp standardization, DQ quarantine, Mon–Fri 09:00–18:00 business-hours engine, Star Schema CSV export |
| EDA & SLA Notebook | `notebooks/it_helpdesk_eda_and_sla.ipynb` | Interactive Python exploration & audit notebook |
| Oracle SQL Scripts | `sql/01_oracle_ddl.sql` … `04_oracle_views_and_plsql.sql` | Oracle 19c/21c DDL, SQL*Loader guide, window-function SLA queries, views, and PL/SQL functions/procedures |
| SQL-vs-Python Parity Check | `src/run_sql_verification.py`, `reports/sql_python_parity.json` | Automated reconciliation of headline & priority metrics |
| 20-Ticket Manual Audit | `src/verify_20_tickets.py`, `reports/sample_20_ticket_audit.md` | Stratified 20-ticket audit covering P1–P4, weekends, reopens, and open tickets |
| Data Quality & Insights Reports | `reports/data_quality_report.md`, `reports/insights_summary.md` | Full anomaly log + executive HCLTech operational recommendations |
| Interactive Dashboard & Charts | `reports/interactive_sla_dashboard.html`, `reports/figures/` | Offline interactive SLA dashboard with live slicers + 4 static charts |
| Power BI Assets | `powerbi/dax_measures.dax`, `powerbi/hcl_theme.json`, `powerbi/powerbi_setup_guide.md` | Ready-to-import DAX measures, corporate theme, and `.pbix` assembly steps |
| Automated Test Suite | `tests/test_pipeline.py` | Unit tests for weekend boundaries, reopened penalties, open backlog, negative durations, and parity |

---

## Quick Start

```powershell
# 1. Generate raw ITSM dataset (with controlled DQ anomalies)
python -m src.generate_dataset

# 2. Run ETL cleaning, Star Schema export, and Data Quality report
python -m src.etl_cleaning

# 3. Verify SQL vs Python parity and 20-ticket audit
python -m src.run_sql_verification
python -m src.verify_20_tickets

# 4. Generate static figures, insights summary, and interactive HTML dashboard
python -m src.generate_analytics_and_charts

# 5. Run full test suite
python -m unittest discover -s tests -v
```

Open `reports/interactive_sla_dashboard.html` in any browser to explore the interactive dashboard immediately, or follow `powerbi/powerbi_setup_guide.md` to build the `.pbix` in Power BI Desktop from `data/processed/star_schema/`.

---

## Pushing to GitHub

```powershell
git remote add origin https://github.com/<your-username>/hcl-it-helpdesk-ticket-analysis.git
git branch -M main
git push -u origin main
```
