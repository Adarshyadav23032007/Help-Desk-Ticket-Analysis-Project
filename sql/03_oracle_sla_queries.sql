-- ============================================================================
-- 03_oracle_sla_queries.sql
-- Core Oracle Analytical Queries: SLA Breaches, MTTR, Reopens & Backlog
-- ============================================================================

-- 1. Executive Headline KPIs (Closed vs. Open Backlog cleanly separated)
SELECT
    COUNT(*)                                                                  AS total_valid_tickets,
    SUM(CASE WHEN is_open_backlog = 0 THEN 1 ELSE 0 END)                      AS closed_tickets,
    SUM(CASE WHEN is_open_backlog = 1 THEN 1 ELSE 0 END)                      AS open_backlog_tickets,
    ROUND(100.0 * SUM(is_reopened) / COUNT(*), 2)                             AS reopen_rate_pct,
    ROUND(AVG(CASE WHEN is_open_backlog = 0 THEN calendar_resolution_hrs END), 2) AS avg_calendar_mttr_hrs,
    ROUND(AVG(CASE WHEN is_open_backlog = 0 THEN business_resolution_hrs END), 2) AS avg_business_mttr_hrs,
    ROUND(AVG(CASE WHEN is_open_backlog = 0 THEN effective_sla_hrs END), 2)       AS avg_effective_sla_hrs,
    SUM(CASE WHEN is_open_backlog = 0 AND is_sla_breached = 1 THEN 1 ELSE 0 END)  AS sla_breached_tickets,
    ROUND(
        100.0 * SUM(CASE WHEN is_open_backlog = 0 AND is_sla_breached = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN is_open_backlog = 0 THEN 1 ELSE 0 END), 0),
        2
    )                                                                         AS sla_breach_pct,
    ROUND(AVG(csat_score), 2)                                                 AS avg_csat_score
FROM fact_tickets;


-- 2. SLA Breach & MTTR Breakdown by Priority (with Severity Ranking)
SELECT
    p.priority_code,
    p.priority_label,
    p.clock_type,
    p.sla_target_hrs,
    COUNT(*)                                                                  AS total_tickets,
    SUM(CASE WHEN f.is_open_backlog = 0 THEN 1 ELSE 0 END)                    AS closed_tickets,
    SUM(CASE WHEN f.is_open_backlog = 1 THEN 1 ELSE 0 END)                    AS open_tickets,
    ROUND(AVG(CASE WHEN f.is_open_backlog = 0 THEN f.calendar_resolution_hrs END), 2) AS avg_cal_hrs,
    ROUND(AVG(CASE WHEN f.is_open_backlog = 0 THEN f.business_resolution_hrs END), 2) AS avg_bus_hrs,
    ROUND(AVG(CASE WHEN f.is_open_backlog = 0 THEN f.effective_sla_hrs END), 2)       AS avg_eff_sla_hrs,
    SUM(CASE WHEN f.is_open_backlog = 0 AND f.is_sla_breached = 1 THEN 1 ELSE 0 END)  AS breached_count,
    ROUND(
        100.0 * SUM(CASE WHEN f.is_open_backlog = 0 AND f.is_sla_breached = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN f.is_open_backlog = 0 THEN 1 ELSE 0 END), 0),
        2
    )                                                                         AS breach_rate_pct
FROM fact_tickets f
JOIN dim_priority p ON f.priority_key = p.priority_key
GROUP BY p.priority_code, p.priority_label, p.clock_type, p.sla_target_hrs, p.severity_rank
ORDER BY p.severity_rank;


-- 3. Category Performance & Breach Ranking (RANK & DENSE_RANK Window Functions)
SELECT
    c.category,
    c.service_line,
    COUNT(*)                                                                  AS total_tickets,
    SUM(CASE WHEN f.is_open_backlog = 0 THEN 1 ELSE 0 END)                    AS closed_tickets,
    ROUND(AVG(CASE WHEN f.is_open_backlog = 0 THEN f.effective_sla_hrs END), 2) AS avg_eff_sla_hrs,
    ROUND(100.0 * SUM(f.is_reopened) / COUNT(*), 2)                           AS reopen_rate_pct,
    ROUND(
        100.0 * SUM(CASE WHEN f.is_open_backlog = 0 AND f.is_sla_breached = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN f.is_open_backlog = 0 THEN 1 ELSE 0 END), 0),
        2
    )                                                                         AS breach_rate_pct,
    RANK() OVER (
        ORDER BY
            100.0 * SUM(CASE WHEN f.is_open_backlog = 0 AND f.is_sla_breached = 1 THEN 1 ELSE 0 END)
            / NULLIF(SUM(CASE WHEN f.is_open_backlog = 0 THEN 1 ELSE 0 END), 0) DESC
    )                                                                         AS breach_severity_rank
FROM fact_tickets f
JOIN dim_category c ON f.category_key = c.category_key
GROUP BY c.category, c.service_line
ORDER BY breach_rate_pct DESC;


-- 4. Reopened Ticket Impact Analysis (First-Time Fix vs Reopened Tickets)
SELECT
    CASE WHEN is_reopened = 1 THEN 'Reopened (>=1)' ELSE 'Never Reopened (0)' END AS reopen_cohort,
    COUNT(*)                                                                  AS closed_tickets,
    ROUND(AVG(calendar_resolution_hrs), 2)                                    AS avg_cal_mttr_hrs,
    ROUND(AVG(effective_sla_hrs), 2)                                          AS avg_eff_sla_hrs,
    ROUND(100.0 * SUM(is_sla_breached) / COUNT(*), 2)                         AS breach_rate_pct,
    ROUND(AVG(csat_score), 2)                                                 AS avg_csat
FROM fact_tickets
WHERE is_open_backlog = 0
GROUP BY CASE WHEN is_reopened = 1 THEN 'Reopened (>=1)' ELSE 'Never Reopened (0)' END;


-- 5. Weekend vs. Weekday Created Tickets (SLA & Calendar Time Comparison)
SELECT
    CASE WHEN created_is_weekend = 1 THEN 'Weekend (Sat/Sun)' ELSE 'Weekday (Mon-Fri)' END AS intake_window,
    COUNT(*)                                                                  AS closed_tickets,
    ROUND(AVG(calendar_resolution_hrs), 2)                                    AS avg_calendar_hrs,
    ROUND(AVG(business_resolution_hrs), 2)                                    AS avg_business_hrs,
    ROUND(100.0 * SUM(is_sla_breached) / COUNT(*), 2)                         AS breach_rate_pct
FROM fact_tickets
WHERE is_open_backlog = 0
GROUP BY CASE WHEN created_is_weekend = 1 THEN 'Weekend (Sat/Sun)' ELSE 'Weekday (Mon-Fri)' END;


-- 6. Open Backlog Aging Profile (Tickets with No Close Time)
SELECT
    p.priority_code,
    f.backlog_aging_bucket,
    COUNT(*)                                                                  AS open_tickets,
    ROUND(AVG(f.backlog_age_days), 2)                                         AS avg_age_days,
    MAX(f.backlog_age_days)                                                   AS max_age_days
FROM fact_tickets f
JOIN dim_priority p ON f.priority_key = p.priority_key
WHERE f.is_open_backlog = 1
GROUP BY p.priority_code, p.severity_rank, f.backlog_aging_bucket
ORDER BY p.severity_rank, f.backlog_aging_bucket;


-- 7. Monthly Trend & 3-Month Rolling Breach Rate (Window Frame)
WITH monthly_metrics AS (
    SELECT
        d.year_month,
        COUNT(*) AS total_tickets,
        SUM(CASE WHEN f.is_open_backlog = 0 THEN 1 ELSE 0 END) AS closed_tickets,
        ROUND(
            100.0 * SUM(CASE WHEN f.is_open_backlog = 0 AND f.is_sla_breached = 1 THEN 1 ELSE 0 END)
            / NULLIF(SUM(CASE WHEN f.is_open_backlog = 0 THEN 1 ELSE 0 END), 0),
            2
        ) AS monthly_breach_pct,
        ROUND(AVG(CASE WHEN f.is_open_backlog = 0 THEN f.effective_sla_hrs END), 2) AS avg_eff_sla_hrs
    FROM fact_tickets f
    JOIN dim_date d ON f.created_date_key = d.date_key
    GROUP BY d.year_month
)
SELECT
    year_month,
    total_tickets,
    closed_tickets,
    monthly_breach_pct,
    ROUND(AVG(monthly_breach_pct) OVER (
        ORDER BY year_month
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 2) AS rolling_3m_breach_pct,
    avg_eff_sla_hrs
FROM monthly_metrics
ORDER BY year_month;


-- 8. Support Tier & Agent Leaderboard (DENSE_RANK within Support Tier)
SELECT
    a.support_tier,
    a.agent_id,
    a.agent_name,
    a.assignment_group,
    COUNT(*)                                                                  AS closed_tickets,
    ROUND(AVG(f.effective_sla_hrs), 2)                                        AS avg_eff_sla_hrs,
    ROUND(100.0 * SUM(f.is_sla_breached) / COUNT(*), 2)                       AS breach_rate_pct,
    ROUND(AVG(f.csat_score), 2)                                               AS avg_csat,
    DENSE_RANK() OVER (
        PARTITION BY a.support_tier
        ORDER BY 100.0 * SUM(f.is_sla_breached) / COUNT(*) ASC, AVG(f.csat_score) DESC
    )                                                                         AS tier_performance_rank
FROM fact_tickets f
JOIN dim_agent a ON f.agent_key = a.agent_key
WHERE f.is_open_backlog = 0
GROUP BY a.support_tier, a.agent_id, a.agent_name, a.assignment_group
ORDER BY a.support_tier, tier_performance_rank;
