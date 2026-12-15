"""Generate publication-grade matplotlib figures, executive insights, and an offline interactive HTML dashboard."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLEAN_PATH = PROJECT_ROOT / "data" / "processed" / "helpdesk_tickets_clean.csv"
DQ_PATH = PROJECT_ROOT / "reports" / "data_quality_summary.json"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

HCL_NAVY = "#1F4E78"
HCL_BLUE = "#0072CE"
HCL_TEAL = "#00A3A1"
HCL_AMBER = "#D97706"
HCL_RED = "#DC2626"
HCL_SLATE = "#475569"


def build_charts(df: pd.DataFrame) -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    closed = df[df["is_open_backlog"] == 0].copy()
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#CBD5E1", "axes.linewidth": 0.8})

    # 1. SLA Breach Rate & Avg Effective SLA Hours by Priority
    prio_order = ["P1", "P2", "P3", "P4"]
    p_stats = (
        closed.groupby("priority")
        .agg(
            breach_pct=("is_sla_breached", lambda s: 100.0 * s.mean()),
            avg_eff_hrs=("effective_sla_hrs", "mean"),
            target_hrs=("sla_target_hrs", "first"),
            tickets=("ticket_id", "count"),
        )
        .reindex(prio_order)
        .reset_index()
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.4))
    colors = [HCL_RED if x > 20 else (HCL_AMBER if x > 12 else HCL_TEAL) for x in p_stats["breach_pct"]]
    bars = ax1.bar(p_stats["priority"], p_stats["breach_pct"], color=colors, width=0.55)
    ax1.set_title("SLA Breach Rate (%) by Priority", fontweight="bold", color=HCL_NAVY)
    ax1.set_ylabel("Breach Rate (%)")
    ax1.set_ylim(0, max(p_stats["breach_pct"]) * 1.25)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    for bar, val in zip(bars, p_stats["breach_pct"]):
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 0.6, f"{val:.1f}%", ha="center", fontweight="bold")

    x = range(len(p_stats))
    ax2.bar([i - 0.18 for i in x], p_stats["avg_eff_hrs"], width=0.36, label="Actual Avg Effective SLA (h)", color=HCL_BLUE)
    ax2.bar([i + 0.18 for i in x], p_stats["target_hrs"], width=0.36, label="SLA Target (h)", color="#94A3B8")
    ax2.set_xticks(list(x))
    ax2.set_xticklabels(p_stats["priority"])
    ax2.set_title("Effective MTTR vs. SLA Target (Hours)", fontweight="bold", color=HCL_NAVY)
    ax2.set_ylabel("Hours")
    ax2.legend(frameon=False)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "sla_breach_by_priority.png", dpi=160)
    plt.close(fig)

    # 2. SLA Breach Rate by Category
    c_stats = (
        closed.groupby("category")
        .agg(breach_pct=("is_sla_breached", lambda s: 100.0 * s.mean()), tickets=("ticket_id", "count"))
        .sort_values("breach_pct", ascending=True)
        .reset_index()
    )
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    bars = ax.barh(c_stats["category"], c_stats["breach_pct"], color=HCL_NAVY, height=0.6)
    ax.set_title("SLA Breach Rate (%) by IT Category", fontweight="bold", color=HCL_NAVY)
    ax.set_xlabel("SLA Breach Rate (%)")
    ax.set_xlim(0, max(c_stats["breach_pct"]) * 1.2)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    for bar, val, cnt in zip(bars, c_stats["breach_pct"], c_stats["tickets"]):
        ax.text(val + 0.4, bar.get_y() + bar.get_height() / 2, f"{val:.1f}% ({cnt} tix)", va="center", fontsize=9)
    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "sla_breach_by_category.png", dpi=160)
    plt.close(fig)

    # 3. Monthly Trend & Reopened Ticket Impact
    m_stats = (
        closed.groupby("created_year_month")
        .agg(
            tickets=("ticket_id", "count"),
            breach_pct=("is_sla_breached", lambda s: 100.0 * s.mean()),
        )
        .reset_index()
        .sort_values("created_year_month")
    )
    reopen_stats = (
        closed.groupby("is_reopened")
        .agg(
            breach_pct=("is_sla_breached", lambda s: 100.0 * s.mean()),
            avg_eff_hrs=("effective_sla_hrs", "mean"),
        )
        .reset_index()
    )
    reopen_stats["label"] = reopen_stats["is_reopened"].map({0: "Never Reopened", 1: "Reopened (>=1)"})

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.4))
    ax1.plot(m_stats["created_year_month"], m_stats["breach_pct"], marker="o", color=HCL_BLUE, linewidth=2.4)
    ax1.fill_between(m_stats["created_year_month"], m_stats["breach_pct"], color=HCL_BLUE, alpha=0.12)
    ax1.set_title("Monthly SLA Breach Rate Trend", fontweight="bold", color=HCL_NAVY)
    ax1.set_ylabel("Breach Rate (%)")
    ax1.grid(linestyle="--", alpha=0.4)
    for x_v, y_v in zip(m_stats["created_year_month"], m_stats["breach_pct"]):
        ax1.text(x_v, y_v + 0.6, f"{y_v:.1f}%", ha="center", fontsize=8.5)

    bars = ax2.bar(reopen_stats["label"], reopen_stats["breach_pct"], color=[HCL_TEAL, HCL_RED], width=0.48)
    ax2.set_title("Reopened Ticket Impact on SLA Breach (%)", fontweight="bold", color=HCL_NAVY)
    ax2.set_ylabel("Breach Rate (%)")
    ax2.set_ylim(0, max(reopen_stats["breach_pct"]) * 1.22)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    for bar, val in zip(bars, reopen_stats["breach_pct"]):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 1.0, f"{val:.1f}%", ha="center", fontweight="bold")
    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "monthly_trend_and_reopen_impact.png", dpi=160)
    plt.close(fig)

    # 4. Open Backlog Aging & Support Tier Performance
    open_df = df[df["is_open_backlog"] == 1].copy()
    bucket_order = ["0-2 Days", "3-7 Days", "8-14 Days", "15+ Days"]
    b_counts = open_df["backlog_aging_bucket"].value_counts().reindex(bucket_order, fill_value=0)
    tier_stats = (
        closed.groupby("support_tier")
        .agg(breach_pct=("is_sla_breached", lambda s: 100.0 * s.mean()), avg_csat=("csat_score", "mean"))
        .reindex(["L1", "L2", "L3"])
        .reset_index()
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.4))
    bars1 = ax1.bar(b_counts.index, b_counts.values, color=[HCL_TEAL, HCL_BLUE, HCL_AMBER, HCL_RED], width=0.55)
    ax1.set_title("Open Backlog Aging Profile (Unclosed Tickets)", fontweight="bold", color=HCL_NAVY)
    ax1.set_ylabel("Open Ticket Count")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    for bar, val in zip(bars1, b_counts.values):
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 1.5, str(int(val)), ha="center", fontweight="bold")

    bars2 = ax2.bar(tier_stats["support_tier"], tier_stats["breach_pct"], color=[HCL_TEAL, HCL_BLUE, HCL_NAVY], width=0.48)
    ax2.set_title("SLA Breach Rate (%) by Support Tier", fontweight="bold", color=HCL_NAVY)
    ax2.set_ylabel("Breach Rate (%)")
    ax2.set_ylim(0, max(tier_stats["breach_pct"]) * 1.25)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    for bar, val in zip(bars2, tier_stats["breach_pct"]):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 0.6, f"{val:.1f}%", ha="center", fontweight="bold")
    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "open_backlog_aging_and_tiers.png", dpi=160)
    plt.close(fig)


def write_insights_summary(df: pd.DataFrame, dq_summary: Dict[str, Any]) -> Dict[str, Any]:
    closed = df[df["is_open_backlog"] == 0]
    open_df = df[df["is_open_backlog"] == 1]

    total_valid = len(df)
    closed_cnt = len(closed)
    open_cnt = len(open_df)
    breach_pct = round(100.0 * closed["is_sla_breached"].mean(), 2)
    cal_mttr = round(float(closed["calendar_resolution_hrs"].mean()), 2)
    bus_mttr = round(float(closed["business_resolution_hrs"].mean()), 2)
    eff_mttr = round(float(closed["effective_sla_hrs"].mean()), 2)
    reopen_rate = round(100.0 * df["is_reopened"].mean(), 2)
    fcr_rate = round(100.0 * closed["fcr_flag"].mean(), 2)
    avg_csat = round(float(closed["csat_score"].dropna().mean()), 2)

    prio_summary = (
        closed.groupby("priority")
        .agg(
            closed_cnt=("ticket_id", "count"),
            breach_pct=("is_sla_breached", lambda s: round(100.0 * s.mean(), 2)),
            avg_eff_hrs=("effective_sla_hrs", lambda s: round(float(s.mean()), 2)),
            target_hrs=("sla_target_hrs", "first"),
        )
        .reindex(["P1", "P2", "P3", "P4"])
    )

    cat_summary = (
        closed.groupby("category")
        .agg(
            closed_cnt=("ticket_id", "count"),
            breach_pct=("is_sla_breached", lambda s: round(100.0 * s.mean(), 2)),
            reopen_pct=("is_reopened", lambda s: round(100.0 * s.mean(), 2)),
        )
        .sort_values("breach_pct", ascending=False)
    )

    reopen_cmp = (
        closed.groupby("is_reopened")
        .agg(
            cnt=("ticket_id", "count"),
            breach_pct=("is_sla_breached", lambda s: round(100.0 * s.mean(), 2)),
            avg_eff=("effective_sla_hrs", lambda s: round(float(s.mean()), 2)),
            csat=("csat_score", lambda s: round(float(s.dropna().mean()), 2)),
        )
    )

    wknd_cmp = (
        closed.groupby("created_is_weekend")
        .agg(
            cnt=("ticket_id", "count"),
            cal_hrs=("calendar_resolution_hrs", lambda s: round(float(s.mean()), 2)),
            bus_hrs=("business_resolution_hrs", lambda s: round(float(s.mean()), 2)),
            breach_pct=("is_sla_breached", lambda s: round(100.0 * s.mean(), 2)),
        )
    )

    top_cat = cat_summary.index[0]
    top_cat_breach = cat_summary.iloc[0]["breach_pct"]
    best_cat = cat_summary.index[-1]
    best_cat_breach = cat_summary.iloc[-1]["breach_pct"]

    reopen_yes_breach = reopen_cmp.loc[1, "breach_pct"]
    reopen_no_breach = reopen_cmp.loc[0, "breach_pct"]
    reopen_yes_csat = reopen_cmp.loc[1, "csat"]
    reopen_no_csat = reopen_cmp.loc[0, "csat"]

    aged_15plus = int((open_df["backlog_aging_bucket"] == "15+ Days").sum())

    lines = [
        "# Executive Insights Summary: IT Help-Desk SLA & Service Desk Performance",
        "",
        "## 1. Headline Operational Scorecard",
        f"- **Valid Tickets Analyzed:** {total_valid:,} (cleaned from {dq_summary['raw_row_count']:,} raw export rows)",
        f"- **Closed / Resolved Tickets:** {closed_cnt:,} ({round(100.0 * closed_cnt / total_valid, 1)}%) | **Open Backlog:** {open_cnt:,}",
        f"- **Overall SLA Breach Rate:** **{breach_pct}%** (SLA Compliance: **{round(100.0 - breach_pct, 2)}%**)",
        f"- **Calendar MTTR:** {cal_mttr} hrs | **Business-Hours MTTR:** {bus_mttr} hrs | **Effective SLA MTTR:** {eff_mttr} hrs",
        f"- **Ticket Reopen Rate:** {reopen_rate}% | **L1 First Contact Resolution (FCR):** {fcr_rate}% | **Avg CSAT:** {avg_csat} / 5.0",
        "",
        "## 2. Priority SLA Performance Breakdown",
        "| Priority | Closed Tickets | SLA Target (h) | Avg Effective SLA (h) | Breach Rate (%) |",
        "|---|---:|---:|---:|---:|",
    ]
    for prio, r in prio_summary.iterrows():
        lines.append(f"| **{prio}** | {int(r['closed_cnt']):,} | {r['target_hrs']} | {r['avg_eff_hrs']} | **{r['breach_pct']}%** |")

    lines.extend(
        [
            "",
            "## 3. Key Operational Findings",
            f"1. **Reopened Tickets Multiply SLA Breaches & Hurt CSAT:** Reopened tickets (`reopen_count >= 1`) suffer a **{reopen_yes_breach}%** SLA breach rate versus **{reopen_no_breach}%** for first-time-resolved tickets, while CSAT drops from **{reopen_no_csat}** to **{reopen_yes_csat}**.",
            f"2. **High-Breach IT Categories:** **{top_cat}** leads SLA breaches at **{top_cat_breach}%**, whereas **{best_cat}** achieves the lowest breach rate at **{best_cat_breach}%**.",
            f"3. **Calendar vs. Business-Hours Distortion:** Weekend-created tickets average **{wknd_cmp.loc[1, 'cal_hrs']} calendar hours** vs. **{wknd_cmp.loc[1, 'bus_hrs']} business hours**. Measuring P2–P4 SLAs on business hours prevents false escalation alerts while keeping 24x7 accountability on P1 Critical incidents.",
            f"4. **Open Backlog Aging Risk:** Out of **{open_cnt}** unclosed tickets excluded from MTTR averages, **{aged_15plus}** tickets have aged **15+ days** and require immediate L2/L3 swarm triage.",
            "",
            "## 4. Actionable Recommendations for HCLTech Managed Services",
            "- **Introduce L1 Resolution Quality Gates:** Require mandatory validation checklists before closing Network/VPN and SAP/ERP tickets at L1 to curb premature closures and reopen loops.",
            "- **Deploy Automated Runbooks for Top-Breaching Categories:** Build self-healing automation scripts and KEDB (Known Error Database) guides for the top two SLA-breaching categories.",
            "- **Institute Weekly Backlog Aging Sweeps:** Route 15+ day open backlog tickets to dedicated L2/L3 escalation huddles and monitor weekly SLA burn-down.",
        ]
    )
    (REPORTS_DIR / "insights_summary.md").write_text("\n".join(lines), encoding="utf-8")

    return {
        "total_valid": total_valid,
        "closed_cnt": closed_cnt,
        "open_cnt": open_cnt,
        "breach_pct": breach_pct,
        "cal_mttr": cal_mttr,
        "bus_mttr": bus_mttr,
        "eff_mttr": eff_mttr,
        "reopen_rate": reopen_rate,
        "fcr_rate": fcr_rate,
        "avg_csat": avg_csat,
    }


def build_interactive_html_dashboard(df: pd.DataFrame) -> None:
    """Create a 100% self-contained interactive HTML SLA dashboard (no external CDN required)."""
    records = df[
        [
            "ticket_id",
            "priority",
            "category",
            "support_tier",
            "region",
            "created_year_month",
            "is_open_backlog",
            "is_reopened",
            "is_sla_breached",
            "calendar_resolution_hrs",
            "business_resolution_hrs",
            "effective_sla_hrs",
            "fcr_flag",
            "csat_score",
            "backlog_aging_bucket",
            "created_is_weekend",
        ]
    ].copy()
    records_json = records.to_json(orient="records")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>HCLTech IT Help-Desk SLA & Ticket Analytics Dashboard</title>
<style>
  :root {{
    --navy: #0F2942;
    --blue: #0072CE;
    --teal: #00A3A1;
    --bg: #F1F5F9;
    --card: #FFFFFF;
    --text: #0F172A;
    --muted: #64748B;
    --red: #DC2626;
    --amber: #D97706;
    --border: #E2E8F0;
  }}
  * {{ box-sizing: border-box; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }}
  body {{ margin: 0; background: var(--bg); color: var(--text); }}
  header {{
    background: linear-gradient(120deg, var(--navy), var(--blue));
    color: #fff; padding: 20px 28px; display: flex; flex-wrap: wrap;
    justify-content: space-between; align-items: center; gap: 16px;
  }}
  header h1 {{ margin: 0; font-size: 20px; font-weight: 700; letter-spacing: 0.2px; }}
  header p {{ margin: 4px 0 0; font-size: 13px; opacity: 0.88; }}
  .badge {{ background: rgba(255,255,255,0.16); padding: 6px 12px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
  .container {{ max-width: 1360px; margin: 20px auto; padding: 0 20px 40px; }}
  .filters {{
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px 18px; display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 12px; margin-bottom: 18px; box-shadow: 0 1px 3px rgba(15,23,42,0.05);
  }}
  .filter-group label {{ display: block; font-size: 11px; font-weight: 700; color: var(--muted); text-transform: uppercase; margin-bottom: 5px; }}
  .filter-group select {{
    width: 100%; padding: 8px 10px; border: 1px solid var(--border); border-radius: 8px;
    background: #F8FAFC; font-size: 13px; color: var(--text);
  }}
  .kpis {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 14px; margin-bottom: 18px;
  }}
  .kpi {{
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    padding: 16px 18px; border-top: 4px solid var(--blue); box-shadow: 0 1px 3px rgba(15,23,42,0.05);
  }}
  .kpi.warn {{ border-top-color: var(--red); }}
  .kpi.teal {{ border-top-color: var(--teal); }}
  .kpi .label {{ font-size: 12px; font-weight: 600; color: var(--muted); }}
  .kpi .value {{ font-size: 26px; font-weight: 800; margin: 6px 0 2px; color: var(--navy); }}
  .kpi .sub {{ font-size: 12px; color: var(--muted); }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 16px; }}
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    padding: 18px 20px; box-shadow: 0 1px 3px rgba(15,23,42,0.05);
  }}
  .card h3 {{ margin: 0 0 14px; font-size: 15px; color: var(--navy); }}
  .bar-row {{ margin-bottom: 11px; }}
  .bar-meta {{ display: flex; justify-content: space-between; font-size: 12.5px; margin-bottom: 4px; font-weight: 600; }}
  .bar-track {{ background: #E2E8F0; border-radius: 999px; height: 11px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 999px; transition: width 0.25s ease; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-size: 11px; text-transform: uppercase; background: #F8FAFC; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>IT Help-Desk SLA & Service Operations Dashboard</h1>
    <p>HCLTech Enterprise ITSM Portfolio Project • Python ETL + Oracle SQL Star Schema + Power BI Parity</p>
  </div>
  <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;">
    <div class="badge">5,020 Valid Tickets • 20/20 Audit Verified</div>
    <a href="https://github.com/Adarshyadav23032007/Help-Desk-Ticket-Analysis-Project" target="_blank" style="background:#fff;color:#0F2942;text-decoration:none;padding:6px 12px;border-radius:999px;font-size:12px;font-weight:700;">GitHub Repo &amp; SQL/Python Code ↗</a>
  </div>
</header>

<div class="container">
  <div class="filters">
    <div class="filter-group">
      <label>Priority</label>
      <select id="fPriority"><option value="ALL">All Priorities</option></select>
    </div>
    <div class="filter-group">
      <label>Category</label>
      <select id="fCategory"><option value="ALL">All Categories</option></select>
    </div>
    <div class="filter-group">
      <label>Support Tier</label>
      <select id="fTier"><option value="ALL">All Tiers (L1/L2/L3)</option></select>
    </div>
    <div class="filter-group">
      <label>Region</label>
      <select id="fRegion"><option value="ALL">All Regions</option></select>
    </div>
    <div class="filter-group">
      <label>Month</label>
      <select id="fMonth"><option value="ALL">All Months</option></select>
    </div>
  </div>

  <div class="kpis" id="kpiGrid"></div>

  <div class="grid">
    <div class="card">
      <h3>SLA Breach Rate (%) by Priority</h3>
      <div id="prioBars"></div>
    </div>
    <div class="card">
      <h3>SLA Breach Rate (%) by IT Category</h3>
      <div id="catBars"></div>
    </div>
    <div class="card">
      <h3>Reopened vs. First-Time Fix & Weekend Impact</h3>
      <div id="cohortTable"></div>
    </div>
    <div class="card">
      <h3>Open Backlog Aging (Unclosed Tickets)</h3>
      <div id="backlogBars"></div>
    </div>
  </div>
</div>

<script>
const DATA = {records_json};

function uniqueSorted(arr) {{
  return [...new Set(arr)].filter(Boolean).sort();
}}

function populateSelect(id, values) {{
  const el = document.getElementById(id);
  values.forEach(v => {{
    const opt = document.createElement('option');
    opt.value = v; opt.textContent = v;
    el.appendChild(opt);
  }});
  el.addEventListener('change', render);
}}

populateSelect('fPriority', ['P1', 'P2', 'P3', 'P4']);
populateSelect('fCategory', uniqueSorted(DATA.map(d => d.category)));
populateSelect('fTier', ['L1', 'L2', 'L3']);
populateSelect('fRegion', uniqueSorted(DATA.map(d => d.region)));
populateSelect('fMonth', uniqueSorted(DATA.map(d => d.created_year_month)));

function avg(arr) {{
  return arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : 0;
}}

function barColor(pct) {{
  if (pct >= 25) return '#DC2626';
  if (pct >= 15) return '#D97706';
  return '#00A3A1';
}}

function render() {{
  const fp = document.getElementById('fPriority').value;
  const fc = document.getElementById('fCategory').value;
  const ft = document.getElementById('fTier').value;
  const fr = document.getElementById('fRegion').value;
  const fm = document.getElementById('fMonth').value;

  const rows = DATA.filter(d =>
    (fp === 'ALL' || d.priority === fp) &&
    (fc === 'ALL' || d.category === fc) &&
    (ft === 'ALL' || d.support_tier === ft) &&
    (fr === 'ALL' || d.region === fr) &&
    (fm === 'ALL' || d.created_year_month === fm)
  );

  const closed = rows.filter(d => d.is_open_backlog === 0);
  const openRows = rows.filter(d => d.is_open_backlog === 1);
  const breachPct = closed.length ? 100 * avg(closed.map(d => d.is_sla_breached)) : 0;
  const busMttr = avg(closed.map(d => d.business_resolution_hrs));
  const calMttr = avg(closed.map(d => d.calendar_resolution_hrs));
  const reopenPct = rows.length ? 100 * avg(rows.map(d => d.is_reopened)) : 0;
  const csatVals = closed.map(d => d.csat_score).filter(v => v !== null && !isNaN(v));
  const avgCsat = avg(csatVals);

  document.getElementById('kpiGrid').innerHTML = `
    <div class="kpi"><div class="label">Total Valid Tickets</div><div class="value">${{rows.length.toLocaleString()}}</div><div class="sub">${{closed.length.toLocaleString()}} Closed</div></div>
    <div class="kpi warn"><div class="label">SLA Breach Rate</div><div class="value">${{breachPct.toFixed(2)}}%</div><div class="sub">Compliance: ${{(100-breachPct).toFixed(2)}}%</div></div>
    <div class="kpi teal"><div class="label">Business-Hours MTTR</div><div class="value">${{busMttr.toFixed(2)}}h</div><div class="sub">Calendar MTTR: ${{calMttr.toFixed(2)}}h</div></div>
    <div class="kpi"><div class="label">Open Backlog</div><div class="value">${{openRows.length.toLocaleString()}}</div><div class="sub">Excluded from MTTR</div></div>
    <div class="kpi warn"><div class="label">Reopen Rate</div><div class="value">${{reopenPct.toFixed(2)}}%</div><div class="sub">Avg CSAT: ${{avgCsat.toFixed(2)}} / 5.0</div></div>
  `;

  // Priority bars
  const prios = ['P1', 'P2', 'P3', 'P4'];
  document.getElementById('prioBars').innerHTML = prios.map(p => {{
    const sub = closed.filter(d => d.priority === p);
    const pct = sub.length ? 100 * avg(sub.map(d => d.is_sla_breached)) : 0;
    const eff = avg(sub.map(d => d.effective_sla_hrs));
    return `<div class="bar-row">
      <div class="bar-meta"><span>${{p}} (${{sub.length}} closed, ${{eff.toFixed(1)}}h avg)</span><span>${{pct.toFixed(1)}}%</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${{Math.min(100, pct*2)}}%;background:${{barColor(pct)}}"></div></div>
    </div>`;
  }}).join('');

  // Category bars
  const cats = uniqueSorted(closed.map(d => d.category)).map(c => {{
    const sub = closed.filter(d => d.category === c);
    return {{ name: c, cnt: sub.length, pct: 100 * avg(sub.map(d => d.is_sla_breached)) }};
  }}).sort((a, b) => b.pct - a.pct);

  document.getElementById('catBars').innerHTML = cats.map(c => `
    <div class="bar-row">
      <div class="bar-meta"><span>${{c.name}} (${{c.cnt}})</span><span>${{c.pct.toFixed(1)}}%</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${{Math.min(100, c.pct*2)}}%;background:${{barColor(c.pct)}}"></div></div>
    </div>
  `).join('');

  // Cohort table
  const cohorts = [
    ['Never Reopened', closed.filter(d => d.is_reopened === 0)],
    ['Reopened (>=1)', closed.filter(d => d.is_reopened === 1)],
    ['Weekday Created', closed.filter(d => d.created_is_weekend === 0)],
    ['Weekend Created', closed.filter(d => d.created_is_weekend === 1)],
  ];
  document.getElementById('cohortTable').innerHTML = `
    <table>
      <thead><tr><th>Cohort</th><th>Closed</th><th>Cal MTTR</th><th>Bus MTTR</th><th>Breach %</th></tr></thead>
      <tbody>
        ${{cohorts.map(([name, sub]) => `
          <tr>
            <td><strong>${{name}}</strong></td>
            <td>${{sub.length.toLocaleString()}}</td>
            <td>${{avg(sub.map(d => d.calendar_resolution_hrs)).toFixed(2)}}h</td>
            <td>${{avg(sub.map(d => d.business_resolution_hrs)).toFixed(2)}}h</td>
            <td><strong>${{(sub.length ? 100 * avg(sub.map(d => d.is_sla_breached)) : 0).toFixed(1)}}%</strong></td>
          </tr>
        `).join('')}}
      </tbody>
    </table>
  `;

  // Open backlog aging
  const buckets = ['0-2 Days', '3-7 Days', '8-14 Days', '15+ Days'];
  const maxB = Math.max(1, ...buckets.map(b => openRows.filter(d => d.backlog_aging_bucket === b).length));
  document.getElementById('backlogBars').innerHTML = buckets.map((b, idx) => {{
    const cnt = openRows.filter(d => d.backlog_aging_bucket === b).length;
    const cols = ['#00A3A1', '#0072CE', '#D97706', '#DC2626'];
    return `<div class="bar-row">
      <div class="bar-meta"><span>${{b}}</span><span>${{cnt}} open tickets</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${{(100*cnt/maxB).toFixed(1)}}%;background:${{cols[idx]}}"></div></div>
    </div>`;
  }}).join('');
}}

render();
</script>
</body>
</html>
"""
    (REPORTS_DIR / "interactive_sla_dashboard.html").write_text(html, encoding="utf-8")
    (PROJECT_ROOT / "index.html").write_text(html, encoding="utf-8")


def main() -> None:
    df = pd.read_csv(CLEAN_PATH)
    dq_summary = json.loads(DQ_PATH.read_text(encoding="utf-8"))
    build_charts(df)
    metrics = write_insights_summary(df, dq_summary)
    build_interactive_html_dashboard(df)
    print("Generated charts, insights_summary.md, and interactive_sla_dashboard.html:", json.dumps(metrics))


if __name__ == "__main__":
    main()
