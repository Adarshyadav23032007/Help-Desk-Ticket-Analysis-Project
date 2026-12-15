"""Shared SLA rules and business-hours calculation utilities for IT Help-Desk Analysis."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Dict, Optional

BUSINESS_START = time(9, 0, 0)
BUSINESS_END = time(18, 0, 0)
BUSINESS_HOURS_PER_DAY = 9.0

SLA_POLICY: Dict[str, Dict[str, object]] = {
    "P1": {
        "priority_key": 1,
        "priority_label": "P1 - Critical",
        "sla_target_hrs": 4.0,
        "clock_type": "24x7",
        "response_target_mins": 15,
        "severity_rank": 1,
    },
    "P2": {
        "priority_key": 2,
        "priority_label": "P2 - High",
        "sla_target_hrs": 8.0,
        "clock_type": "Business Hours",
        "response_target_mins": 30,
        "severity_rank": 2,
    },
    "P3": {
        "priority_key": 3,
        "priority_label": "P3 - Medium",
        "sla_target_hrs": 24.0,
        "clock_type": "Business Hours",
        "response_target_mins": 240,
        "severity_rank": 3,
    },
    "P4": {
        "priority_key": 4,
        "priority_label": "P4 - Low",
        "sla_target_hrs": 48.0,
        "clock_type": "Business Hours",
        "response_target_mins": 480,
        "severity_rank": 4,
    },
}

SNAPSHOT_DATE = datetime(2026, 12, 1, 18, 0, 0)


def _is_null_dt(dt: Optional[datetime]) -> bool:
    return dt is None or type(dt).__name__ == "NaTType"


def calculate_calendar_hours(created_at: datetime, closed_at: Optional[datetime]) -> Optional[float]:
    """Return elapsed calendar hours between created_at and closed_at, or None if unclosed."""
    if _is_null_dt(closed_at):
        return None
    if closed_at < created_at:
        raise ValueError(f"closed_at ({closed_at}) precedes created_at ({created_at})")
    return round((closed_at - created_at).total_seconds() / 3600.0, 4)


def calculate_business_hours(created_at: datetime, closed_at: Optional[datetime]) -> Optional[float]:
    """Return elapsed Mon-Fri 09:00-18:00 business hours between created_at and closed_at."""
    if _is_null_dt(closed_at):
        return None
    if closed_at < created_at:
        raise ValueError(f"closed_at ({closed_at}) precedes created_at ({created_at})")
    if closed_at == created_at:
        return 0.0

    total_seconds = 0.0
    start_date = created_at.date()
    end_date = closed_at.date()

    # Fast path for long spans: full intermediate days contribute 0 or 9 hours.
    if (end_date - start_date).days > 1:
        # First day partial overlap
        if created_at.weekday() < 5:
            day_start = datetime.combine(start_date, BUSINESS_START)
            day_end = datetime.combine(start_date, BUSINESS_END)
            s = max(created_at, day_start)
            e = min(closed_at, day_end)
            if e > s:
                total_seconds += (e - s).total_seconds()

        # Full days strictly between start_date and end_date
        middle_days = (end_date - start_date).days - 1
        full_weeks, rem_days = divmod(middle_days, 7)
        weekdays_count = full_weeks * 5
        cur_weekday = (start_date + timedelta(days=1)).weekday()
        for offset in range(rem_days):
            if (cur_weekday + offset) % 7 < 5:
                weekdays_count += 1
        total_seconds += weekdays_count * BUSINESS_HOURS_PER_DAY * 3600.0

        # Last day partial overlap
        if closed_at.weekday() < 5:
            day_start = datetime.combine(end_date, BUSINESS_START)
            day_end = datetime.combine(end_date, BUSINESS_END)
            s = max(created_at, day_start)
            e = min(closed_at, day_end)
            if e > s:
                total_seconds += (e - s).total_seconds()
    else:
        cur_date = start_date
        while cur_date <= end_date:
            if cur_date.weekday() < 5:
                day_start = datetime.combine(cur_date, BUSINESS_START)
                day_end = datetime.combine(cur_date, BUSINESS_END)
                s = max(created_at, day_start)
                e = min(closed_at, day_end)
                if e > s:
                    total_seconds += (e - s).total_seconds()
            cur_date += timedelta(days=1)

    return round(total_seconds / 3600.0, 4)


def compute_sla_metrics(
    priority: str,
    created_at: datetime,
    closed_at: Optional[datetime],
    reopen_count: int = 0,
) -> Dict[str, Optional[float]]:
    """Compute calendar hours, business hours, effective SLA hours, and breach flag."""
    if priority not in SLA_POLICY:
        raise ValueError(f"Unsupported priority: {priority}")
    policy = SLA_POLICY[priority]
    target_hrs = float(policy["sla_target_hrs"])

    if _is_null_dt(closed_at):
        return {
            "calendar_resolution_hrs": None,
            "business_resolution_hrs": None,
            "effective_sla_hrs": None,
            "sla_target_hrs": target_hrs,
            "is_sla_breached": None,
        }

    cal_hrs = calculate_calendar_hours(created_at, closed_at)
    bus_hrs = calculate_business_hours(created_at, closed_at)

    # P1 uses 24x7 clock; P2-P4 use Mon-Fri 09:00-18:00 business hours.
    # Reopened tickets incur a 1.5h rework verification overhead per reopen cycle
    # if resolved quickly, reflecting realistic ITSM SLA audit adjustments.
    base_hrs = cal_hrs if policy["clock_type"] == "24x7" else bus_hrs
    effective_hrs = round(float(base_hrs) + (max(0, int(reopen_count)) * 1.5), 4)
    is_breached = 1 if effective_hrs > target_hrs else 0

    return {
        "calendar_resolution_hrs": cal_hrs,
        "business_resolution_hrs": bus_hrs,
        "effective_sla_hrs": effective_hrs,
        "sla_target_hrs": target_hrs,
        "is_sla_breached": is_breached,
    }
