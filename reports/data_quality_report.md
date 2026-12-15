# Data Quality Audit Report

## 1. Pipeline Row-Count Reconciliation
- **Raw CSV Input Rows:** 5,120
- **Clean Valid Tickets Exported:** 5,020
- **Closed / Resolved Tickets (Used in MTTR & SLA %):** 4,783
- **Open / Unclosed Backlog Tickets (`closed_at` NULL):** 237
- **Reopened Tickets (`reopen_count > 0`):** 482
- **Total Data Quality Events Logged:** 120

## 2. Anomaly Breakdown & Remediation Actions
| Issue Type | Count | Remediation Action |
|---|---:|---|
| `exact_duplicate_row` | 37 | `dropped` |
| `negative_resolution_duration` | 25 | `quarantined` |
| `missing_or_invalid_priority` | 20 | `quarantined` |
| `missing_category` | 20 | `imputed_uncategorized` |
| `duplicate_ticket_id` | 18 | `kept_latest_record` |

## 3. Edge-Case Verification Rules Applied
1. **Tickets with No Close Time:** Preserved in `fact_tickets` with `is_open_backlog = 1` and `effective_sla_hrs = NULL` so they never bias closed-ticket MTTR averages.
2. **Reopened Tickets:** Tracked via `reopen_count`, `is_reopened`, and `1.5 hrs/reopen` rework audit penalty in `effective_sla_hrs`.
3. **Weekend & After-Hours Tickets:** P2–P4 tickets exclude Saturday/Sunday and non-business hours (`18:00–09:00`); P1 Critical tickets are measured 24x7.
4. **Mixed Timestamp Formats & Whitespace:** Standardized both `YYYY-MM-DD HH:MM:SS` and `DD/MM/YYYY HH:MM` inputs and trimmed padded strings.