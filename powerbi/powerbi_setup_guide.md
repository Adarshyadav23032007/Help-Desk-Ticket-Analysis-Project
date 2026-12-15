# Power BI Desktop (`.pbix`) Build Guide

Because `.pbix` files are binary packages created inside Power BI Desktop, this repository provides the normalized Star Schema CSVs, corporate JSON theme, and verified DAX measures so you can assemble and save `HCL_IT_Helpdesk_SLA_Dashboard.pbix` in under 10 minutes. (An offline interactive preview is also available immediately at `reports/interactive_sla_dashboard.html`.)

## 1. Import Star Schema Tables
Open **Power BI Desktop** -> **Get Data -> Text/CSV** (or connect to your Oracle database using `sql/01_oracle_ddl.sql`) and load the 6 tables from `data/processed/star_schema/`:
1. `fact_tickets.csv`
2. `dim_date.csv`
3. `dim_priority.csv`
4. `dim_category.csv`
5. `dim_agent.csv`
6. `dim_location.csv`

## 2. Configure Relationships (Model View)
Set 1-to-many (`1:*`) single-direction filters from dimensions to `fact_tickets`:
- `dim_date[date_key]` -> `fact_tickets[created_date_key]` (Active)
- `dim_date[date_key]` -> `fact_tickets[closed_date_key]` (Inactive, for `USERELATIONSHIP` if needed)
- `dim_priority[priority_key]` -> `fact_tickets[priority_key]`
- `dim_category[category_key]` -> `fact_tickets[category_key]`
- `dim_agent[agent_key]` -> `fact_tickets[agent_key]`
- `dim_location[location_key]` -> `fact_tickets[location_key]`

## 3. Apply Theme & Create Measures
1. **View -> Themes -> Browse for themes** -> select `powerbi/hcl_theme.json`.
2. Create a `_Measures` table (**Home -> Enter Data**) and paste the DAX formulas from `powerbi/dax_measures.dax`.
3. Format percentage measures (`SLA Breach Rate %`, `SLA Compliance Rate %`, `Reopen Rate %`, `L1 FCR Rate %`) as `0.00%` and MTTR measures as `0.00`.

## 4. Recommended 3-Page Dashboard Layout
- **Page 1 — Executive SLA Overview:**
  - 5 KPI Cards: `Total Valid Tickets`, `SLA Breach Rate %`, `Avg Business MTTR (Hrs)`, `Open Backlog Tickets`, `Reopen Rate %`
  - Slicers: `dim_priority[priority_code]`, `dim_category[category]`, `dim_location[region]`, `dim_date[year_month]`
  - Visuals: Clustered Bar (`SLA Breach Rate %` by Priority & Category), Line Chart (`SLA Breach Rate %` by Month), Donut (`Closed vs Open Backlog`)
- **Page 2 — Reopened Tickets & Tier Drill-Down:**
  - Matrix: `dim_agent[support_tier]` -> `dim_agent[assignment_group]` -> `dim_agent[agent_name]` with `Closed Tickets`, `Avg Effective SLA (Hrs)`, `SLA Breach Rate %`, `Avg CSAT Score`
  - Comparison Bar: Reopened (`is_reopened = 1`) vs. First-Time Fix (`is_reopened = 0`)
- **Page 3 — Open Backlog Watchlist:**
  - Column Chart: `Open Backlog Tickets` by `backlog_aging_bucket`
  - Detail Table: `ticket_id`, `priority_code`, `category`, `agent_name`, `status`, `backlog_age_days` (sorted descending by age)
