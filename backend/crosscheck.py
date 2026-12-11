from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any

from backend.models import CrosscheckDayResult, DailyRecord, HourlyRecord

TEMP_SCALE_CELSIUS: float = 41.0


def _select_evenly_spaced_dates(dates: list[date], sample_days: int) -> list[date]:
    """Select up to sample_days dates evenly distributed across a sorted date list."""
    total = len(dates)
    if total == 0 or sample_days <= 0:
        return []
    if sample_days >= total:
        return list(dates)
    if sample_days == 1:
        return [dates[0]]

    step = (total - 1) / (sample_days - 1)
    indices = [round(i * step) for i in range(sample_days)]
    return [dates[idx] for idx in indices]


def crosscheck_hourly_vs_daily(
    hourly_records: list[HourlyRecord],
    daily_records: list[DailyRecord],
    sample_days: int = 10,
    temp_tolerance: float = 0.05,
) -> dict[str, Any]:
    """Cross-check aggregated hourly records against daily records using normalized temp [0, 1]."""
    if sample_days < 1:
        raise ValueError(f"sample_days must be >= 1, got {sample_days}.")

    hourly_by_day: dict[date, list[HourlyRecord]] = defaultdict(list)
    for h_rec in hourly_records:
        hourly_by_day[h_rec.dteday].append(h_rec)

    daily_by_day: dict[date, DailyRecord] = {d_rec.dteday: d_rec for d_rec in daily_records}
    common_dates = sorted(set(hourly_by_day.keys()) & set(daily_by_day.keys()))

    if not common_dates:
        return {
            "status": "empty",
            "message": "No overlapping dates found between hourly and daily datasets.",
            "sample_days_requested": sample_days,
            "days_checked": 0,
            "passed_days": 0,
            "failed_days": 0,
            "all_passed": False,
            "temp_unit": "normalized",
            "temp_scale_celsius": TEMP_SCALE_CELSIUS,
            "temp_tolerance": temp_tolerance,
            "results": [],
        }

    selected_dates = _select_evenly_spaced_dates(common_dates, sample_days)
    results: list[CrosscheckDayResult] = []

    for current_date in selected_dates:
        day_hours = hourly_by_day[current_date]
        daily = daily_by_day[current_date]

        hours_present = len(day_hours)
        hourly_cnt_sum = sum(r.cnt for r in day_hours)
        hourly_cnt_mean = round(hourly_cnt_sum / hours_present, 2)
        hourly_cnt_max = max(r.cnt for r in day_hours)
        hourly_casual_sum = sum(r.casual for r in day_hours)
        hourly_registered_sum = sum(r.registered for r in day_hours)

        # Keep normalized [0, 1] values in backend storage & validation
        hourly_temp_mean = round(sum(r.temp for r in day_hours) / hours_present, 4)
        daily_temp = round(daily.temp, 4)

        cnt_diff = hourly_cnt_sum - daily.cnt
        temp_diff = round(abs(hourly_temp_mean - daily_temp), 4)

        counts_match = (
            cnt_diff == 0
            and hourly_casual_sum == daily.casual
            and hourly_registered_sum == daily.registered
        )
        temp_within_tol = temp_diff <= temp_tolerance
        passed = counts_match and temp_within_tol

        results.append(
            CrosscheckDayResult(
                dteday=current_date,
                hours_present=hours_present,
                hourly_cnt_mean=hourly_cnt_mean,
                hourly_cnt_max=hourly_cnt_max,
                hourly_cnt_sum=hourly_cnt_sum,
                daily_cnt=daily.cnt,
                cnt_diff=cnt_diff,
                hourly_casual_sum=hourly_casual_sum,
                daily_casual=daily.casual,
                hourly_registered_sum=hourly_registered_sum,
                daily_registered=daily.registered,
                hourly_temp_mean=hourly_temp_mean,
                daily_temp=daily_temp,
                temp_diff=temp_diff,
                is_complete_day=(hours_present == 24),
                passed=passed,
            )
        )

    passed_days = sum(1 for item in results if item.passed)
    failed_days = len(results) - passed_days

    return {
        "status": "ok",
        "sample_days_requested": sample_days,
        "days_checked": len(results),
        "passed_days": passed_days,
        "failed_days": failed_days,
        "all_passed": failed_days == 0,
        "temp_unit": "normalized",
        "temp_scale_celsius": TEMP_SCALE_CELSIUS,
        "temp_tolerance": temp_tolerance,
        "results": [item.to_dict() for item in results],
    }