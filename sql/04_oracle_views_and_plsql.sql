-- ============================================================================
-- 04_oracle_views_and_plsql.sql
-- Production Oracle Reporting Views & PL/SQL Business-Hours / SLA Alert Logic
-- ============================================================================

-- View 1: Executive Priority & Category SLA Matrix (Power BI DirectQuery Ready)
CREATE OR REPLACE VIEW vw_sla_priority_category_summary AS
SELECT
    p.priority_code,
    p.priority_label,
    p.sla_target_hrs,
    c.category,
    c.service_line,
    COUNT(*) AS total_tickets,
    SUM(CASE WHEN f.is_open_backlog = 0 THEN 1 ELSE 0 END) AS closed_tickets,
    SUM(CASE WHEN f.is_open_backlog = 1 THEN 1 ELSE 0 END) AS open_tickets,
    SUM(f.is_reopened) AS reopened_tickets,
    ROUND(AVG(CASE WHEN f.is_open_backlog = 0 THEN f.business_resolution_hrs END), 2) AS avg_bus_hrs,
    ROUND(AVG(CASE WHEN f.is_open_backlog = 0 THEN f.effective_sla_hrs END), 2) AS avg_eff_sla_hrs,
    SUM(CASE WHEN f.is_open_backlog = 0 AND f.is_sla_breached = 1 THEN 1 ELSE 0 END) AS sla_breached_count,
    ROUND(
        100.0 * SUM(CASE WHEN f.is_open_backlog = 0 AND f.is_sla_breached = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN f.is_open_backlog = 0 THEN 1 ELSE 0 END), 0),
        2
    ) AS sla_breach_pct
FROM fact_tickets f
JOIN dim_priority p ON f.priority_key = p.priority_key
JOIN dim_category c ON f.category_key = c.category_key
GROUP BY p.priority_code, p.priority_label, p.sla_target_hrs, c.category, c.service_line;


-- View 2: High-Risk Open Backlog Watchlist
CREATE OR REPLACE VIEW vw_open_backlog_watchlist AS
SELECT
    f.ticket_id,
    p.priority_code,
    c.category,
    a.agent_name,
    a.support_tier,
    l.delivery_center,
    f.status,
    f.created_at,
    f.backlog_age_days,
    f.backlog_aging_bucket
FROM fact_tickets f
JOIN dim_priority p ON f.priority_key = p.priority_key
JOIN dim_category c ON f.category_key = c.category_key
JOIN dim_agent a    ON f.agent_key = a.agent_key
JOIN dim_location l ON f.location_key = l.location_key
WHERE f.is_open_backlog = 1;


-- PL/SQL Function: Compute Mon-Fri 09:00-18:00 Business Hours in Oracle
CREATE OR REPLACE FUNCTION fn_calc_business_hours (
    p_created_at IN TIMESTAMP,
    p_closed_at  IN TIMESTAMP
) RETURN NUMBER IS
    v_cur_date     DATE;
    v_end_date     DATE;
    v_day_start    TIMESTAMP;
    v_day_end      TIMESTAMP;
    v_overlap_s    TIMESTAMP;
    v_overlap_e    TIMESTAMP;
    v_total_hrs    NUMBER := 0;
    v_iso_dow      NUMBER;
BEGIN
    IF p_closed_at IS NULL THEN
        RETURN NULL;
    END IF;
    IF p_closed_at < p_created_at THEN
        RAISE_APPLICATION_ERROR(-20001, 'closed_at cannot precede created_at');
    END IF;

    v_cur_date := TRUNC(CAST(p_created_at AS DATE));
    v_end_date := TRUNC(CAST(p_closed_at AS DATE));

    WHILE v_cur_date <= v_end_date LOOP
        -- ISO weekday: 1=Mon .. 5=Fri, 6=Sat, 7=Sun (nls-independent via TRUNC - TRUNC('IW'))
        v_iso_dow := (v_cur_date - TRUNC(v_cur_date, 'IW')) + 1;
        IF v_iso_dow BETWEEN 1 AND 5 THEN
            v_day_start := CAST(v_cur_date AS TIMESTAMP) + INTERVAL '9' HOUR;
            v_day_end   := CAST(v_cur_date AS TIMESTAMP) + INTERVAL '18' HOUR;
            v_overlap_s := GREATEST(p_created_at, v_day_start);
            v_overlap_e := LEAST(p_closed_at, v_day_end);
            IF v_overlap_e > v_overlap_s THEN
                v_total_hrs := v_total_hrs +
                    (EXTRACT(DAY FROM (v_overlap_e - v_overlap_s)) * 24 +
                     EXTRACT(HOUR FROM (v_overlap_e - v_overlap_s)) +
                     EXTRACT(MINUTE FROM (v_overlap_e - v_overlap_s)) / 60 +
                     EXTRACT(SECOND FROM (v_overlap_e - v_overlap_s)) / 3600);
            END IF;
        END IF;
        v_cur_date := v_cur_date + 1;
    END LOOP;

    RETURN ROUND(v_total_hrs, 4);
END;
/

-- PL/SQL Procedure: Audit & Refresh SLA Breach Flags on FACT_TICKETS
CREATE OR REPLACE PROCEDURE sp_audit_sla_breaches (
    p_breach_count OUT NUMBER
) IS
BEGIN
    UPDATE fact_tickets f
    SET is_sla_breached = CASE
            WHEN f.is_open_backlog = 1 THEN NULL
            WHEN f.effective_sla_hrs > f.sla_target_hrs THEN 1
            ELSE 0
        END;

    SELECT COUNT(*)
    INTO p_breach_count
    FROM fact_tickets
    WHERE is_open_backlog = 0
      AND is_sla_breached = 1;

    COMMIT;
END;
/
