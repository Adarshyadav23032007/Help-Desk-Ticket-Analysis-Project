-- ============================================================================
-- 01_oracle_ddl.sql
-- Enterprise IT Help-Desk Ticket Analysis (Oracle 19c / 21c Star Schema DDL)
-- ============================================================================

-- Staging table for raw ITSM CSV ingestion
CREATE TABLE stg_helpdesk_tickets_raw (
    ticket_id          VARCHAR2(30),
    created_at_raw     VARCHAR2(40),
    first_response_raw VARCHAR2(40),
    closed_at_raw      VARCHAR2(40),
    status             VARCHAR2(40),
    priority           VARCHAR2(10),
    category           VARCHAR2(80),
    sub_category       VARCHAR2(100),
    service_line       VARCHAR2(80),
    channel            VARCHAR2(40),
    reopen_count       NUMBER(5),
    agent_id           VARCHAR2(20),
    agent_name         VARCHAR2(80),
    support_tier       VARCHAR2(10),
    assignment_group   VARCHAR2(60),
    shift_window       VARCHAR2(40),
    region             VARCHAR2(30),
    country            VARCHAR2(40),
    delivery_center    VARCHAR2(40),
    csat_score         NUMBER(3,1),
    ingest_batch_id    VARCHAR2(40) DEFAULT 'BATCH_001',
    ingested_ts        TIMESTAMP DEFAULT SYSTIMESTAMP
);

-- Data Quality Exception Audit Log
CREATE TABLE dq_audit_log (
    audit_id           NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id          VARCHAR2(30),
    issue_type         VARCHAR2(60) NOT NULL,
    action_taken       VARCHAR2(60) NOT NULL,
    logged_ts          TIMESTAMP DEFAULT SYSTIMESTAMP
);

-- Dimension: Date
CREATE TABLE dim_date (
    date_key           NUMBER(8) PRIMARY KEY,
    full_date          DATE NOT NULL,
    year_num           NUMBER(4) NOT NULL,
    quarter_num        NUMBER(1) NOT NULL,
    month_num          NUMBER(2) NOT NULL,
    month_name         VARCHAR2(10) NOT NULL,
    year_month         VARCHAR2(7) NOT NULL,
    day_of_week        NUMBER(1) NOT NULL,
    day_name           VARCHAR2(15) NOT NULL,
    is_weekend         NUMBER(1) CHECK (is_weekend IN (0, 1))
);

-- Dimension: Priority & SLA Target Policy
CREATE TABLE dim_priority (
    priority_key       NUMBER(3) PRIMARY KEY,
    priority_code      VARCHAR2(5) UNIQUE NOT NULL,
    priority_label     VARCHAR2(30) NOT NULL,
    sla_target_hrs     NUMBER(6,2) NOT NULL,
    clock_type         VARCHAR2(20) NOT NULL,
    severity_rank      NUMBER(2) NOT NULL
);

-- Dimension: Category & Service Line
CREATE TABLE dim_category (
    category_key       NUMBER(6) PRIMARY KEY,
    category           VARCHAR2(80) NOT NULL,
    sub_category       VARCHAR2(100) NOT NULL,
    service_line       VARCHAR2(80) NOT NULL,
    CONSTRAINT uq_dim_cat UNIQUE (category, sub_category, service_line)
);

-- Dimension: Agent & Support Tier
CREATE TABLE dim_agent (
    agent_key          NUMBER(6) PRIMARY KEY,
    agent_id           VARCHAR2(20) UNIQUE NOT NULL,
    agent_name         VARCHAR2(80) NOT NULL,
    support_tier       VARCHAR2(10) NOT NULL,
    assignment_group   VARCHAR2(60) NOT NULL,
    shift_window       VARCHAR2(40) NOT NULL
);

-- Dimension: Delivery Location
CREATE TABLE dim_location (
    location_key       NUMBER(6) PRIMARY KEY,
    region             VARCHAR2(30) NOT NULL,
    country            VARCHAR2(40) NOT NULL,
    delivery_center    VARCHAR2(40) NOT NULL,
    CONSTRAINT uq_dim_loc UNIQUE (region, country, delivery_center)
);

-- Fact Table: IT Help-Desk Tickets
CREATE TABLE fact_tickets (
    ticket_id               VARCHAR2(30) PRIMARY KEY,
    created_date_key        NUMBER(8) NOT NULL REFERENCES dim_date(date_key),
    closed_date_key         NUMBER(8) REFERENCES dim_date(date_key),
    priority_key            NUMBER(3) NOT NULL REFERENCES dim_priority(priority_key),
    category_key            NUMBER(6) NOT NULL REFERENCES dim_category(category_key),
    agent_key               NUMBER(6) NOT NULL REFERENCES dim_agent(agent_key),
    location_key            NUMBER(6) NOT NULL REFERENCES dim_location(location_key),
    created_at              TIMESTAMP NOT NULL,
    first_response_at       TIMESTAMP,
    closed_at               TIMESTAMP,
    status                  VARCHAR2(30) NOT NULL,
    channel                 VARCHAR2(40) NOT NULL,
    reopen_count            NUMBER(4) DEFAULT 0 NOT NULL,
    is_reopened             NUMBER(1) CHECK (is_reopened IN (0, 1)),
    is_open_backlog         NUMBER(1) CHECK (is_open_backlog IN (0, 1)),
    backlog_age_days        NUMBER(8,2),
    backlog_aging_bucket    VARCHAR2(20),
    calendar_resolution_hrs NUMBER(10,4),
    business_resolution_hrs NUMBER(10,4),
    effective_sla_hrs       NUMBER(10,4),
    sla_target_hrs          NUMBER(6,2) NOT NULL,
    is_sla_breached         NUMBER(1) CHECK (is_sla_breached IN (0, 1)),
    first_response_mins     NUMBER(10,2),
    fcr_flag                NUMBER(1) CHECK (fcr_flag IN (0, 1)),
    created_is_weekend      NUMBER(1) CHECK (created_is_weekend IN (0, 1)),
    csat_score              NUMBER(3,1),
    CONSTRAINT chk_closed_after_created CHECK (closed_at IS NULL OR closed_at >= created_at)
);

-- Analytical Performance Indexes
CREATE INDEX idx_fact_tickets_created_dt ON fact_tickets (created_date_key);
CREATE INDEX idx_fact_tickets_prio_cat   ON fact_tickets (priority_key, category_key);
CREATE INDEX idx_fact_tickets_breach     ON fact_tickets (is_open_backlog, is_sla_breached);
CREATE INDEX idx_fact_tickets_agent      ON fact_tickets (agent_key);
