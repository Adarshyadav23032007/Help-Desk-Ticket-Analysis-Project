# Data Model: Star Schema & Entity-Relationship Design

## 1. Star Schema Overview (Power BI & Oracle Data Warehouse)
The analytical layer follows a **Kimball Star Schema** optimized for Oracle SQL analytics and Power BI DAX slicing across time, priority, category, support tier, and agent/team dimensions.

```mermaid
erDiagram
    FACT_TICKETS ||--o{ DIM_DATE : "created_date_key"
    FACT_TICKETS ||--o{ DIM_PRIORITY : "priority_key"
    FACT_TICKETS ||--o{ DIM_CATEGORY : "category_key"
    FACT_TICKETS ||--o{ DIM_AGENT : "agent_key"
    FACT_TICKETS ||--o{ DIM_LOCATION : "location_key"

    FACT_TICKETS {
        string ticket_id PK
        int created_date_key FK
        int closed_date_key FK
        int priority_key FK
        int category_key FK
        int agent_key FK
        int location_key FK
        timestamp created_at
        timestamp first_response_at
        timestamp closed_at
        string status
        string channel
        int reopen_count
        int is_reopened
        int is_open_backlog
        number calendar_resolution_hrs
        number business_resolution_hrs
        number effective_sla_hrs
        number sla_target_hrs
        int is_sla_breached
        number first_response_mins
        int fcr_flag
        number csat_score
    }

    DIM_DATE {
        int date_key PK
        date full_date
        int year_num
        int quarter_num
        int month_num
        string month_name
        string year_month
        int day_of_week
        string day_name
        int is_weekend
    }

    DIM_PRIORITY {
        int priority_key PK
        string priority_code
        string priority_label
        number sla_target_hrs
        string clock_type
        int severity_rank
    }

    DIM_CATEGORY {
        int category_key PK
        string category_name
        string sub_category
        string service_line
    }

    DIM_AGENT {
        int agent_key PK
        string agent_id
        string agent_name
        string support_tier
        string assignment_group
        string shift_window
    }

    DIM_LOCATION {
        int location_key PK
        string region
        string country
        string delivery_center
    }
```

## 2. Raw Staging vs. Curated Layer
1. **`STG_HELPDESK_TICKETS_RAW` (Oracle Staging Table):** Ingests raw CSV rows with minimal type assumptions plus `INGEST_BATCH_ID` and `DQ_STATUS` flags.
2. **`DQ_AUDIT_LOG` (Data Quality Exceptions):** Captures duplicate rows, negative durations (`closed_at < created_at`), missing mandatory fields, and timestamp format anomalies.
3. **`FACT_HELPDESK_TICKETS` + Dimensions (Curated Star Schema):** Clean, deduplicated, business-hour-enriched records powering Oracle analytical views and Power BI imports.
