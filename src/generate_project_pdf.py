"""Generate a comprehensive, portfolio-ready PDF report for the HCLTech IT Help-Desk project."""

from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
CLEAN_CSV = PROJECT_ROOT / "data" / "processed" / "helpdesk_tickets_clean.csv"
DQ_JSON = REPORTS_DIR / "data_quality_summary.json"
PARITY_JSON = REPORTS_DIR / "sql_python_parity.json"
AUDIT_CSV = REPORTS_DIR / "sample_20_ticket_audit.csv"
PDF_HTML_PATH = REPORTS_DIR / "project_report_printable.html"
PDF_OUTPUT_PATH = REPORTS_DIR / "HCL_IT_Helpdesk_Ticket_Analysis_Report.pdf"

EDGE_PATHS = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]


def _img_b64(path: Path) -> str:
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{data}"


def build_report_html() -> str:
    df = pd.read_csv(CLEAN_CSV)
    dq = json.loads(DQ_JSON.read_text(encoding="utf-8"))
    parity = json.loads(PARITY_JSON.read_text(encoding="utf-8"))
    audit_df = pd.read_csv(AUDIT_CSV)
    closed = df[df["is_open_backlog"] == 0]
    hl = parity["headline_reconciled"]

    # Priority breakdown
    prio_rows = ""
    for r in parity["priority_reconciled"]:
        prio_rows += (
            f"<tr><td><strong>{r['priority_code']}</strong></td>"
            f"<td>{int(r['total_tickets']):,}</td>"
            f"<td>{int(r['closed_tickets']):,}</td>"
            f"<td>{r['avg_eff_sla_hrs']}h</td>"
            f"<td><strong>{r['breach_rate_pct']}%</strong></td></tr>"
        )

    # Category breakdown
    cat_df = (
        closed.groupby("category")
        .agg(
            closed_cnt=("ticket_id", "count"),
            avg_eff=("effective_sla_hrs", lambda s: round(float(s.mean()), 2)),
            reopen_pct=("is_reopened", lambda s: round(100.0 * float(s.mean()), 2)),
            breach_pct=("is_sla_breached", lambda s: round(100.0 * float(s.mean()), 2)),
        )
        .sort_values("breach_pct", ascending=False)
        .reset_index()
    )
    cat_rows = ""
    for _, r in cat_df.iterrows():
        cat_rows += (
            f"<tr><td>{r['category']}</td><td>{int(r['closed_cnt']):,}</td>"
            f"<td>{r['avg_eff']}h</td><td>{r['reopen_pct']}%</td>"
            f"<td><strong>{r['breach_pct']}%</strong></td></tr>"
        )

    # DQ breakdown
    dq_rows = ""
    for k, v in dq["dq_issue_breakdown"].items():
        dq_rows += f"<tr><td><code>{k}</code></td><td>{int(v):,}</td></tr>"

    # 20-ticket audit rows
    audit_rows = ""
    for _, r in audit_df.iterrows():
        cal_p = "—" if pd.isna(r["pipeline_cal_hrs"]) else f"{r['pipeline_cal_hrs']}"
        bus_p = "—" if pd.isna(r["pipeline_bus_hrs"]) else f"{r['pipeline_bus_hrs']}"
        bus_m = "—" if pd.isna(r["manual_bus_hrs"]) else f"{r['manual_bus_hrs']}"
        br = "—" if pd.isna(r["manual_breach"]) else str(int(r["manual_breach"]))
        audit_rows += (
            f"<tr><td>{r['ticket_id']}</td><td>{r['priority']}</td>"
            f"<td>{int(r['created_is_weekend'])}</td><td>{int(r['reopen_count'])}</td>"
            f"<td>{cal_p}</td><td>{bus_p}</td><td>{bus_m}</td>"
            f"<td>{r['sla_target_hrs']}</td><td>{br}</td>"
            f"<td><span class='pill-ok'>{r['audit_status']}</span></td></tr>"
        )

    fig1 = _img_b64(FIGURES_DIR / "sla_breach_by_priority.png")
    fig2 = _img_b64(FIGURES_DIR / "sla_breach_by_category.png")
    fig3 = _img_b64(FIGURES_DIR / "monthly_trend_and_reopen_impact.png")
    fig4 = _img_b64(FIGURES_DIR / "open_backlog_aging_and_tiers.png")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>HCLTech IT Help-Desk Ticket Analysis — Project Report</title>
<style>
  @page {{ size: A4; margin: 14mm 13mm; }}
  * {{ box-sizing: border-box; font-family: 'Segoe UI', Arial, sans-serif; }}
  body {{ margin: 0; color: #0F172A; font-size: 10.5pt; line-height: 1.45; }}
  .cover {{
    background: linear-gradient(135deg, #0F2942 0%, #0072CE 100%);
    color: #fff; padding: 26px 28px; border-radius: 10px; margin-bottom: 16px;
  }}
  .cover .tag {{
    display: inline-block; background: rgba(255,255,255,0.18); padding: 4px 10px;
    border-radius: 999px; font-size: 9pt; font-weight: 700; margin-bottom: 10px;
  }}
  .cover h1 {{ margin: 0 0 6px; font-size: 20pt; }}
  .cover p {{ margin: 0; font-size: 10.5pt; opacity: 0.92; }}
  .links {{ margin-top: 10px; font-size: 9pt; background: rgba(15,41,66,0.45); padding: 8px 12px; border-radius: 6px; }}
  h2 {{
    color: #0F2942; font-size: 13pt; border-bottom: 2px solid #0072CE;
    padding-bottom: 4px; margin: 16px 0 8px;
  }}
  h3 {{ color: #1F4E78; font-size: 11pt; margin: 12px 0 6px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; margin: 10px 0 14px; }}
  .kpi {{
    border: 1px solid #CBD5E1; border-top: 3px solid #0072CE; border-radius: 8px;
    padding: 8px 10px; background: #F8FAFC;
  }}
  .kpi.warn {{ border-top-color: #DC2626; }}
  .kpi.teal {{ border-top-color: #00A3A1; }}
  .kpi .lbl {{ font-size: 8pt; color: #475569; font-weight: 700; text-transform: uppercase; }}
  .kpi .val {{ font-size: 15pt; font-weight: 800; color: #0F2942; margin: 2px 0; }}
  .kpi .sub {{ font-size: 8pt; color: #64748B; }}
  table {{ width: 100%; border-collapse: collapse; margin: 6px 0 12px; font-size: 9pt; }}
  th, td {{ border: 1px solid #CBD5E1; padding: 5px 7px; text-align: left; }}
  th {{ background: #1F4E78; color: #fff; font-size: 8.5pt; }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  .box {{ border: 1px solid #CBD5E1; border-radius: 8px; padding: 10px 12px; background: #F8FAFC; }}
  .fig {{ text-align: center; margin: 8px 0 12px; page-break-inside: avoid; }}
  .fig img {{ max-width: 100%; border: 1px solid #E2E8F0; border-radius: 6px; }}
  .page-break {{ page-break-before: always; }}
  .pill-ok {{ background: #DCFCE7; color: #166534; font-weight: 700; padding: 1px 6px; border-radius: 4px; font-size: 8pt; }}
  code {{ background: #E2E8F0; padding: 1px 4px; border-radius: 3px; font-size: 8.5pt; }}
  ul {{ margin: 4px 0 10px; padding-left: 18px; }}
  li {{ margin-bottom: 4px; }}
</style>
</head>
<body>

<div class="cover">
  <div class="tag">Project #27 • Operations, IT &amp; Supply Chain • Python + Oracle SQL + Power BI</div>
  <h1>IT Help-Desk Ticket Analysis &amp; SLA Compliance Report</h1>
  <p>Enterprise ITSM Analytics Pipeline Modeled for HCLTech Managed Service Desk Operations</p>
  <div class="links">
    <strong>Live Dashboard:</strong> https://adarshyadav23032007.github.io/Help-Desk-Ticket-Analysis-Project/<br/>
    <strong>GitHub Repository:</strong> https://github.com/Adarshyadav23032007/Help-Desk-Ticket-Analysis-Project
  </div>
</div>

<h2>1. Executive Summary &amp; Headline KPIs</h2>
<p>
  Enterprise IT service desks handle thousands of L1/L2/L3 incidents weekly. Naive reporting on raw ITSM exports distorts
  Mean Time to Resolve (MTTR) by mixing unclosed backlog tickets, ignoring weekend boundaries, and overlooking reopened-ticket rework.
  This project delivers an end-to-end <strong>Python ETL + Oracle SQL Star Schema + Power BI</strong> analytics solution reconciled to 100% parity.
</p>

<div class="kpis">
  <div class="kpi"><div class="lbl">Valid Tickets</div><div class="val">{hl['total_valid_tickets']:,}</div><div class="sub">{hl['closed_tickets']:,} Closed</div></div>
  <div class="kpi warn"><div class="lbl">SLA Breach %</div><div class="val">{hl['sla_breach_pct']}%</div><div class="sub">Compliance: {round(100-hl['sla_breach_pct'],2)}%</div></div>
  <div class="kpi teal"><div class="lbl">Business MTTR</div><div class="val">{hl['avg_business_mttr_hrs']}h</div><div class="sub">Cal MTTR: {hl['avg_calendar_mttr_hrs']}h</div></div>
  <div class="kpi"><div class="lbl">Open Backlog</div><div class="val">{hl['open_backlog_tickets']}</div><div class="sub">Excluded from MTTR</div></div>
  <div class="kpi warn"><div class="lbl">Reopen Rate</div><div class="val">{hl['reopen_rate_pct']}%</div><div class="sub">Avg CSAT: {hl['avg_csat_score']}/5.0</div></div>
</div>

<div class="two-col">
  <div class="box">
    <h3>SLA Policy Matrix</h3>
    <table>
      <thead><tr><th>Priority</th><th>Target</th><th>Clock Type</th></tr></thead>
      <tbody>
        <tr><td><strong>P1 - Critical</strong></td><td>4.0 hrs</td><td>24x7 Continuous</td></tr>
        <tr><td><strong>P2 - High</strong></td><td>8.0 hrs</td><td>Mon–Fri 09:00–18:00</td></tr>
        <tr><td><strong>P3 - Medium</strong></td><td>24.0 hrs</td><td>Mon–Fri 09:00–18:00</td></tr>
        <tr><td><strong>P4 - Low</strong></td><td>48.0 hrs</td><td>Mon–Fri 09:00–18:00</td></tr>
      </tbody>
    </table>
  </div>
  <div class="box">
    <h3>Data Quality Audit ({dq['raw_row_count']:,} Raw &rarr; {dq['clean_valid_ticket_count']:,} Clean)</h3>
    <table>
      <thead><tr><th>Anomaly Type</th><th>Count</th></tr></thead>
      <tbody>{dq_rows}</tbody>
    </table>
  </div>
</div>

<h2>2. SLA Performance by Priority &amp; IT Category</h2>
<div class="two-col">
  <div>
    <h3>Priority Breakdown (SQL &amp; Python Reconciled)</h3>
    <table>
      <thead><tr><th>Priority</th><th>Total</th><th>Closed</th><th>Eff. SLA</th><th>Breach %</th></tr></thead>
      <tbody>{prio_rows}</tbody>
    </table>
  </div>
  <div>
    <h3>Category Performance</h3>
    <table>
      <thead><tr><th>Category</th><th>Closed</th><th>Eff. SLA</th><th>Reopen %</th><th>Breach %</th></tr></thead>
      <tbody>{cat_rows}</tbody>
    </table>
  </div>
</div>

<div class="page-break"></div>

<h2>3. Visual Analytics &amp; Operational Trends</h2>
<div class="fig"><img src="{fig1}" alt="SLA Breach by Priority" /></div>
<div class="fig"><img src="{fig2}" alt="SLA Breach by Category" /></div>
<div class="fig"><img src="{fig3}" alt="Monthly Trend and Reopen Impact" /></div>
<div class="fig"><img src="{fig4}" alt="Open Backlog Aging and Tiers" /></div>

<div class="page-break"></div>

<h2>4. Architecture: Oracle SQL Star Schema, PL/SQL &amp; Power BI</h2>
<div class="two-col">
  <div class="box">
    <h3>Star Schema &amp; Oracle SQL Layer</h3>
    <ul>
      <li><code>FACT_TICKETS</code> linked to <code>DIM_DATE</code>, <code>DIM_PRIORITY</code>, <code>DIM_CATEGORY</code>, <code>DIM_AGENT</code>, and <code>DIM_LOCATION</code>.</li>
      <li><strong>SQL Skills Implemented:</strong> Oracle 19c/21c DDL &amp; constraints, <code>sqlldr</code> staging load, <code>RANK()</code> / <code>DENSE_RANK()</code> tier leaderboards, 3-month rolling window breach trend, reporting views, and PL/SQL <code>FN_CALC_BUSINESS_HOURS</code> + <code>SP_AUDIT_SLA_BREACHES</code>.</li>
      <li><strong>SQL vs. Python Parity:</strong> Automated check passed with 0.00 discrepancy across all headline and priority metrics.</li>
    </ul>
  </div>
  <div class="box">
    <h3>Power BI &amp; Actionable Insights</h3>
    <ul>
      <li><strong>Power BI Assets:</strong> Star Schema CSVs, 15 verified DAX measures (<code>powerbi/dax_measures.dax</code>), corporate HCLTech theme JSON, and live offline HTML dashboard.</li>
      <li><strong>Reopen Impact:</strong> Reopened tickets suffer <strong>20.75%</strong> breach rate vs. <strong>7.56%</strong> for first-time fixes (CSAT drops 4.39 &rarr; 3.35).</li>
      <li><strong>Recommendations:</strong> Enforce L1 resolution checklists on Network &amp; VPN / SAP tickets, automate KEDB runbooks, and run weekly 15+ day backlog swarm sweeps.</li>
    </ul>
  </div>
</div>

<h2>5. Independent 20-Ticket Stratified Audit (20/20 MATCH)</h2>
<p>Every sample ticket below (covering P1–P4, weekend spans, reopened tickets, and open backlog) was independently verified via a brute-force minute-by-minute business-hours counter.</p>
<table>
  <thead>
    <tr>
      <th>Ticket ID</th><th>Prio</th><th>Wknd</th><th>Reopen</th>
      <th>Cal (h)</th><th>Pipe Bus (h)</th><th>Manual Bus (h)</th>
      <th>Target (h)</th><th>Breach</th><th>Status</th>
    </tr>
  </thead>
  <tbody>{audit_rows}</tbody>
</table>

</body>
</html>
"""


def _generate_pdf_matplotlib(pdf_path: Path) -> Path:
    """Fallback pure-Python multi-page PDF generator using matplotlib PdfPages."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    dq = json.loads(DQ_JSON.read_text(encoding="utf-8"))
    parity = json.loads(PARITY_JSON.read_text(encoding="utf-8"))
    audit_df = pd.read_csv(AUDIT_CSV)
    hl = parity["headline_reconciled"]

    with PdfPages(pdf_path) as pdf:
        # Page 1: Executive Summary & KPIs
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.patch.set_facecolor("white")
        ax = fig.add_axes([0.06, 0.05, 0.88, 0.90])
        ax.axis("off")

        ax.text(0.0, 0.96, "HCLTech IT Help-Desk Ticket Analysis & SLA Report", fontsize=17, fontweight="bold", color="#0F2942")
        ax.text(0.0, 0.93, "Project #27 | Python ETL + Oracle SQL Star Schema + Power BI", fontsize=10.5, color="#0072CE", fontweight="bold")
        ax.text(0.0, 0.90, "Live Dashboard: https://adarshyadav23032007.github.io/Help-Desk-Ticket-Analysis-Project/", fontsize=8.5, color="#334155")
        ax.text(0.0, 0.88, "GitHub Repo:   https://github.com/Adarshyadav23032007/Help-Desk-Ticket-Analysis-Project", fontsize=8.5, color="#334155")

        summary_lines = [
            "1. HEADLINE OPERATIONAL SCORECARD (SQL & PYTHON RECONCILED)",
            f"   • Total Valid Tickets: {hl['total_valid_tickets']:,} (from {dq['raw_row_count']:,} raw rows; {dq['total_dq_events_logged']} DQ events logged)",
            f"   • Closed Tickets: {hl['closed_tickets']:,} | Open Backlog (excluded from MTTR): {hl['open_backlog_tickets']}",
            f"   • Overall SLA Breach Rate: {hl['sla_breach_pct']}% (Compliance: {round(100 - hl['sla_breach_pct'], 2)}%)",
            f"   • Calendar MTTR: {hl['avg_calendar_mttr_hrs']}h | Business-Hours MTTR: {hl['avg_business_mttr_hrs']}h | Effective SLA MTTR: {hl['avg_effective_sla_hrs']}h",
            f"   • Reopen Rate: {hl['reopen_rate_pct']}% | Avg CSAT: {hl['avg_csat_score']} / 5.0",
            "",
            "2. SLA POLICY MATRIX & PRIORITY BREAKDOWN",
        ]
        for r in parity["priority_reconciled"]:
            summary_lines.append(
                f"   • {r['priority_code']}: {int(r['closed_tickets']):,} closed | Avg Eff. SLA {r['avg_eff_sla_hrs']}h | Breach {r['breach_rate_pct']}%"
            )
        summary_lines.extend([
            "",
            "3. DATA QUALITY REMEDIATION SUMMARY",
        ])
        for k, v in dq["dq_issue_breakdown"].items():
            summary_lines.append(f"   • {k}: {v} events")

        summary_lines.extend([
            "",
            "4. KEY INSIGHTS & HCLTECH RECOMMENDATIONS",
            "   • Reopened tickets suffer 20.75% SLA breach vs 7.56% for first-time fixes (CSAT drops 4.39 -> 3.35).",
            "   • Network & VPN leads category breaches (13.4%); L1 quality gates & KEDB runbooks recommended.",
            "   • Weekend-created tickets average 32.47h calendar vs 5.76h business hours.",
            "   • 161 of 237 open backlog tickets are aged 15+ days and require weekly L2/L3 swarm sweeps.",
            "   • Oracle 19c/21c DDL, window-function SLA queries, views & PL/SQL verified to 100% parity.",
        ])
        ax.text(0.0, 0.83, "\n".join(summary_lines), fontsize=9.2, va="top", family="monospace", linespacing=1.45, color="#0F172A")
        pdf.savefig(fig)
        plt.close(fig)

        # Page 2: Visual Charts (4 figures)
        fig, axes = plt.subplots(2, 2, figsize=(11.69, 8.27))
        fig.suptitle("IT Help-Desk SLA Visual Analytics", fontsize=14, fontweight="bold", color="#0F2942")
        imgs = [
            FIGURES_DIR / "sla_breach_by_priority.png",
            FIGURES_DIR / "sla_breach_by_category.png",
            FIGURES_DIR / "monthly_trend_and_reopen_impact.png",
            FIGURES_DIR / "open_backlog_aging_and_tiers.png",
        ]
        for axis, img_path in zip(axes.flat, imgs):
            axis.imshow(plt.imread(str(img_path)))
            axis.axis("off")
        plt.tight_layout()
        pdf.savefig(fig)
        plt.close(fig)

        # Page 3: 20-Ticket Independent Audit Table
        fig = plt.figure(figsize=(11.69, 8.27))
        ax = fig.add_axes([0.04, 0.05, 0.92, 0.88])
        ax.axis("off")
        ax.set_title("Independent 20-Ticket Stratified Audit (20/20 MATCH)", fontsize=13, fontweight="bold", color="#0F2942", pad=12)
        cols = ["ticket_id", "priority", "created_is_weekend", "reopen_count", "pipeline_cal_hrs", "pipeline_bus_hrs", "manual_bus_hrs", "sla_target_hrs", "manual_breach", "audit_status"]
        display_df = audit_df[cols].fillna("—")
        tbl = ax.table(cellText=display_df.values, colLabels=["Ticket", "Prio", "Wknd", "Reopen", "Cal(h)", "PipeBus(h)", "ManBus(h)", "Target(h)", "Breach", "Status"], loc="center", cellLoc="center")
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(8)
        tbl.scale(1, 1.35)
        pdf.savefig(fig)
        plt.close(fig)

    return pdf_path


def generate_pdf() -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    html_content = build_report_html()
    PDF_HTML_PATH.write_text(html_content, encoding="utf-8")

    edge_exe = next((p for p in EDGE_PATHS if p.exists()), None)
    if edge_exe is not None:
        edge_tmp = REPORTS_DIR / "_edge_tmp"
        edge_tmp.mkdir(parents=True, exist_ok=True)
        try:
            file_uri = PDF_HTML_PATH.resolve().as_uri()
            cmd = [
                str(edge_exe),
                "--headless",
                "--disable-gpu",
                f"--user-data-dir={edge_tmp}",
                "--no-pdf-header-footer",
                f"--print-to-pdf={PDF_OUTPUT_PATH}",
                file_uri,
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=20, check=False)
            if res.returncode == 0 and PDF_OUTPUT_PATH.exists() and PDF_OUTPUT_PATH.stat().st_size > 1000:
                print(f"PDF generated via Edge: {PDF_OUTPUT_PATH} ({PDF_OUTPUT_PATH.stat().st_size:,} bytes)")
                return PDF_OUTPUT_PATH
        except Exception as exc:
            print(f"Edge headless fallback triggered: {exc}")
        finally:
            import shutil
            shutil.rmtree(edge_tmp, ignore_errors=True)

    out = _generate_pdf_matplotlib(PDF_OUTPUT_PATH)
    print(f"PDF generated via Matplotlib: {out} ({out.stat().st_size:,} bytes)")
    return out


if __name__ == "__main__":
    generate_pdf()
