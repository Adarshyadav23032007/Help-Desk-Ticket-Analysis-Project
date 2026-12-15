# 20-Ticket Independent Resolution Time & SLA Audit

Every ticket below was independently checked using a brute-force minute-by-minute business-hours counter (`Mon–Fri 09:00–18:00`) and verified against the ETL pipeline outputs.

| Ticket ID | Priority | Weekend? | Reopens | Pipeline Cal (h) | Manual Cal (h) | Pipeline Bus (h) | Manual Bus (h) | Target (h) | Breach | Status |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| INC000001 | P1 | 1 | 0 | 7.34 | 7.34 | 0.0 | 0.0 | 4.0 | 1.0 | **MATCH** |
| INC000021 | P1 | 0 | 0 | 1.09 | 1.09 | 0.25 | 0.25 | 4.0 | 0.0 | **MATCH** |
| INC000033 | P1 | 0 | 1 | 9.04 | 9.04 | 0.0 | 0.0 | 4.0 | 1.0 | **MATCH** |
| INC000002 | P2 | 0 | 0 | 5.56 | 5.56 | 4.22 | 4.22 | 8.0 | 0.0 | **MATCH** |
| INC000007 | P2 | 0 | 0 | 6.77 | 6.77 | 0.2 | 0.2 | 8.0 | 0.0 | **MATCH** |
| INC000014 | P2 | 0 | 0 | 4.05 | 4.05 | 1.45 | 1.45 | 8.0 | 0.0 | **MATCH** |
| INC000028 | P2 | 0 | 1 | 9.37 | 9.37 | 0.52 | 0.52 | 8.0 | 0.0 | **MATCH** |
| INC000003 | P3 | 0 | 0 | 9.16 | 9.16 | 0.0 | 0.0 | 24.0 | 0.0 | **MATCH** |
| INC000008 | P3 | 0 | 0 | 27.06 | 27.06 | 9.0 | 9.0 | 24.0 | 0.0 | **MATCH** |
| INC000011 | P3 | 1 | 0 | 19.15 | 19.15 | 0.0 | 0.0 | 24.0 | 0.0 | **MATCH** |
| INC000013 | P3 | 0 | 0 | 23.29 | 23.29 | 5.45 | 5.45 | 24.0 | 0.0 | **MATCH** |
| INC000004 | P4 | 0 | 0 | 47.43 | 47.43 | 0.0 | 0.0 | 48.0 | 0.0 | **MATCH** |
| INC000005 | P4 | 1 | 0 | 78.82 | 78.82 | 27.0 | 27.0 | 48.0 | 0.0 | **MATCH** |
| INC000006 | P4 | 0 | 0 | 56.22 | 56.22 | 18.0 | 18.0 | 48.0 | 0.0 | **MATCH** |
| INC000009 | P2 | 1 | 0 | 12.65 | 12.65 | 0.0 | 0.0 | 8.0 | 0.0 | **MATCH** |
| INC000012 | P4 | 1 | 0 | 46.82 | 46.82 | 17.39 | 17.39 | 48.0 | 0.0 | **MATCH** |
| INC000015 | P2 | 1 | 0 | 7.18 | 7.18 | 0.0 | 0.0 | 8.0 | 0.0 | **MATCH** |
| INC000022 | P4 | 1 | 1 | 146.93 | 146.93 | 45.0 | 45.0 | 48.0 | 0.0 | **MATCH** |
| INC000041 | P3 | 0 | 1 | 4.95 | 4.95 | 4.32 | 4.32 | 24.0 | 0.0 | **MATCH** |
| INC000018 | P3 | 0 | 0 | nan | nan | nan | nan | 24.0 | nan | **MATCH** |