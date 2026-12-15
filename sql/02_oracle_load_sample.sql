-- ============================================================================
-- 02_oracle_load_sample.sql
-- Oracle SQL*Loader Guidance & Staging-to-Curated Cleansing Merge Pattern
-- ============================================================================

/*
  Option A: Load star_schema CSV files directly using Oracle SQL*Loader (sqlldr)
  ----------------------------------------------------------------------------
  sqlldr userid=itsm_user/password@ORCLPDB1 control=fact_tickets.ctl direct=true

  Sample SQL*Loader control file (fact_tickets.ctl):
    OPTIONS (SKIP=1)
    LOAD DATA
    INFILE '../data/processed/star_schema/fact_tickets.csv'
    INTO TABLE fact_tickets
    FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
    TRAILING NULLCOLS
    (
      ticket_id, created_date_key, closed_date_key, priority_key, category_key,
      agent_key, location_key,
      created_at TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
      first_response_at TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
      closed_at TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
      status, channel, reopen_count, is_reopened, is_open_backlog,
      backlog_age_days, backlog_aging_bucket,
      calendar_resolution_hrs, business_resolution_hrs, effective_sla_hrs,
      sla_target_hrs, is_sla_breached, first_response_mins, fcr_flag,
      created_is_weekend, csat_score
    )
*/

-- Option B: Seed DIM_PRIORITY directly in Oracle
INSERT INTO dim_priority (priority_key, priority_code, priority_label, sla_target_hrs, clock_type, severity_rank)
VALUES (1, 'P1', 'P1 - Critical', 4.0, '24x7', 1);

INSERT INTO dim_priority (priority_key, priority_code, priority_label, sla_target_hrs, clock_type, severity_rank)
VALUES (2, 'P2', 'P2 - High', 8.0, 'Business Hours', 2);

INSERT INTO dim_priority (priority_key, priority_code, priority_label, sla_target_hrs, clock_type, severity_rank)
VALUES (3, 'P3', 'P3 - Medium', 24.0, 'Business Hours', 3);

INSERT INTO dim_priority (priority_key, priority_code, priority_label, sla_target_hrs, clock_type, severity_rank)
VALUES (4, 'P4', 'P4 - Low', 48.0, 'Business Hours', 4);

COMMIT;

-- Deduplication & Anomaly Quarantine Query on Raw Staging Table
-- Keeps latest closed timestamp per ticket_id and excludes negative durations
WITH parsed_stg AS (
    SELECT
        TRIM(ticket_id) AS ticket_id,
        COALESCE(
            TO_TIMESTAMP(NULLIF(TRIM(created_at_raw), ''), 'YYYY-MM-DD HH24:MI:SS'),
            TO_TIMESTAMP(NULLIF(TRIM(created_at_raw), ''), 'DD/MM/YYYY HH24:MI')
        ) AS created_at,
        COALESCE(
            TO_TIMESTAMP(NULLIF(TRIM(closed_at_raw), ''), 'YYYY-MM-DD HH24:MI:SS'),
            TO_TIMESTAMP(NULLIF(TRIM(closed_at_raw), ''), 'DD/MM/YYYY HH24:MI')
        ) AS closed_at,
        TRIM(priority) AS priority,
        NVL(NULLIF(TRIM(category), ''), 'Uncategorized') AS category,
        NVL(reopen_count, 0) AS reopen_count
    FROM stg_helpdesk_tickets_raw
),
ranked_stg AS (
    SELECT
        p.*,
        ROW_NUMBER() OVER (
            PARTITION BY p.ticket_id
            ORDER BY p.closed_at DESC NULLS FIRST
        ) AS rn
    FROM parsed_stg p
)
SELECT
    ticket_id,
    created_at,
    closed_at,
    priority,
    category,
    reopen_count,
    CASE
        WHEN priority NOT IN ('P1', 'P2', 'P3', 'P4') THEN 'QUARANTINE_INVALID_PRIORITY'
        WHEN closed_at IS NOT NULL AND closed_at < created_at THEN 'QUARANTINE_NEGATIVE_DURATION'
        ELSE 'VALID'
    END AS dq_disposition
FROM ranked_stg
WHERE rn = 1;
