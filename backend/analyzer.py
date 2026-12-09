# pyright: reportUnknownMemberType=false
from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray

from backend.models import AnalysisConfig, HourlyRecord

SEASON_LABELS: dict[int, str] = {
    1: "Spring",
    2: "Summer",
    3: "Fall",
    4: "Winter",
}

WEATHER_LABELS: dict[int, str] = {
    1: "Clear / Partly Cloudy",
    2: "Mist / Cloudy",
    3: "Light Snow / Light Rain",
    4: "Heavy Rain / Snow / Fog",
}


def _scalar_float(val: float | np.floating[Any] | np.integer[Any] | NDArray[Any]) -> float:
    """Safely convert a NumPy numeric scalar or 0-D array to a Python float."""
    arr: NDArray[np.float64] = np.asarray(val, dtype=np.float64)
    return float(arr.reshape(()).item())


def _count_true(mask: NDArray[np.bool_]) -> int:
    """Count True values in a boolean NumPy array as a Python int."""
    return int(np.count_nonzero(mask))


def filter_records(records: list[HourlyRecord], config: AnalysisConfig) -> list[HourlyRecord]:
    """Filter hourly records based on the active AnalysisConfig."""
    config.validate()
    filtered: list[HourlyRecord] = []
    for r in records:
        if config.season is not None and r.season != config.season:
            continue
        if config.month is not None and r.mnth != config.month:
            continue
        if config.workingday is not None and r.workingday != config.workingday:
            continue
        if config.weathersit is not None and r.weathersit != config.weathersit:
            continue
        if config.hour_start is not None and r.hr < config.hour_start:
            continue
        if config.hour_end is not None and r.hr > config.hour_end:
            continue
        filtered.append(r)
    return filtered


def compute_basic_stats(values: NDArray[np.float64]) -> dict[str, float]:
    """Compute core descriptive statistics for a 1-D float array."""
    if len(values) == 0:
        return {
            "count": 0.0,
            "mean": 0.0,
            "median": 0.0,
            "std": 0.0,
            "min": 0.0,
            "max": 0.0,
            "sum": 0.0,
            "p25": 0.0,
            "p75": 0.0,
            "p90": 0.0,
        }

    percentiles: NDArray[np.float64] = np.asarray(np.percentile(values, [25, 75, 90]), dtype=np.float64)
    return {
        "count": float(len(values)),
        "mean": round(_scalar_float(np.mean(values)), 2),
        "median": round(_scalar_float(np.median(values)), 2),
        "std": round(_scalar_float(np.std(values)), 2),
        "min": round(_scalar_float(np.min(values)), 2),
        "max": round(_scalar_float(np.max(values)), 2),
        "sum": round(_scalar_float(np.sum(values)), 2),
        "p25": round(float(percentiles[0]), 2),
        "p75": round(float(percentiles[1]), 2),
        "p90": round(float(percentiles[2]), 2),
    }


def run_analysis(records: list[HourlyRecord], config: AnalysisConfig) -> dict[str, Any]:
    """Run full bike-sharing demand analysis and return a JSON-serializable report."""
    filtered = filter_records(records, config)
    total_filtered = len(filtered)

    if total_filtered == 0:
        return {
            "status": "empty",
            "message": "No records match the selected filters.",
            "record_count": 0,
            "total_records": len(records),
            "filters": config.to_dict(),
            "overall": compute_basic_stats(np.array([], dtype=np.float64)),
            "user_split": {
                "casual_total": 0,
                "registered_total": 0,
                "casual_pct": 0.0,
                "registered_pct": 0.0,
                "casual_mean": 0.0,
                "registered_mean": 0.0,
            },
            "peak_cutoff": 0.0,
            "low_cutoff": 0.0,
            "hourly_profile": [],
            "by_season": [],
            "by_weather": [],
            "workingday_comparison": [],
            "top_hours": [],
            "anomalies": {
                "threshold": 0.0,
                "count": 0,
                "pct": 0.0,
                "samples": [],
            },
            "insights": ["No matching data found for the current filter settings."],
        }

    cnt_arr: NDArray[np.float64] = np.array([r.cnt for r in filtered], dtype=np.float64)
    casual_arr: NDArray[np.float64] = np.array([r.casual for r in filtered], dtype=np.float64)
    reg_arr: NDArray[np.float64] = np.array([r.registered for r in filtered], dtype=np.float64)
    hr_arr: NDArray[np.int32] = np.array([r.hr for r in filtered], dtype=np.int32)
    season_arr: NDArray[np.int32] = np.array([r.season for r in filtered], dtype=np.int32)
    weather_arr: NDArray[np.int32] = np.array([r.weathersit for r in filtered], dtype=np.int32)
    work_arr: NDArray[np.int32] = np.array([r.workingday for r in filtered], dtype=np.int32)

    overall = compute_basic_stats(cnt_arr)

    total_rentals = _scalar_float(np.sum(cnt_arr))
    casual_total = _scalar_float(np.sum(casual_arr))
    reg_total = _scalar_float(np.sum(reg_arr))
    user_split: dict[str, Any] = {
        "casual_total": int(casual_total),
        "registered_total": int(reg_total),
        "casual_pct": round((casual_total / total_rentals * 100.0) if total_rentals > 0 else 0.0, 2),
        "registered_pct": round((reg_total / total_rentals * 100.0) if total_rentals > 0 else 0.0, 2),
        "casual_mean": round(_scalar_float(np.mean(casual_arr)), 2),
        "registered_mean": round(_scalar_float(np.mean(reg_arr)), 2),
    }

    min_h = config.hour_start if config.hour_start is not None else 0
    max_h = config.hour_end if config.hour_end is not None else 23

    hourly_means_for_threshold: list[float] = []
    for h in range(min_h, max_h + 1):
        mask_h: NDArray[np.bool_] = hr_arr == h
        if bool(np.any(mask_h)):
            hourly_means_for_threshold.append(_scalar_float(np.mean(cnt_arr[mask_h])))

    valid_means: NDArray[np.float64] = np.array(
        [m for m in hourly_means_for_threshold if m > 0.0], dtype=np.float64
    )
    peak_cutoff = (
        round(_scalar_float(np.percentile(valid_means, config.peak_percentile)), 2)
        if len(valid_means) > 0
        else 0.0
    )
    low_cutoff = (
        round(_scalar_float(np.percentile(valid_means, config.low_percentile)), 2)
        if len(valid_means) > 0
        else 0.0
    )

    hourly_profile: list[dict[str, Any]] = []
    for h in range(min_h, max_h + 1):
        mask_h = hr_arr == h
        if bool(np.any(mask_h)):
            mean_cnt = round(_scalar_float(np.mean(cnt_arr[mask_h])), 2)
            hourly_profile.append(
                {
                    "hour": h,
                    "label": f"{h:02d}:00",
                    "count": _count_true(mask_h),
                    "mean_cnt": mean_cnt,
                    "mean_casual": round(_scalar_float(np.mean(casual_arr[mask_h])), 2),
                    "mean_registered": round(_scalar_float(np.mean(reg_arr[mask_h])), 2),
                    "max_cnt": int(_scalar_float(np.max(cnt_arr[mask_h]))),
                    "is_peak": mean_cnt >= peak_cutoff and mean_cnt > 0.0,
                    "is_low": mean_cnt <= low_cutoff and mean_cnt > 0.0,
                }
            )

    by_season: list[dict[str, Any]] = []
    for s_id, s_name in SEASON_LABELS.items():
        mask_s: NDArray[np.bool_] = season_arr == s_id
        if bool(np.any(mask_s)):
            by_season.append(
                {
                    "season": s_id,
                    "label": s_name,
                    "count": _count_true(mask_s),
                    "mean_cnt": round(_scalar_float(np.mean(cnt_arr[mask_s])), 2),
                    "median_cnt": round(_scalar_float(np.median(cnt_arr[mask_s])), 2),
                    "total_cnt": int(_scalar_float(np.sum(cnt_arr[mask_s]))),
                }
            )

    by_weather: list[dict[str, Any]] = []
    for w_id, w_name in WEATHER_LABELS.items():
        mask_w: NDArray[np.bool_] = weather_arr == w_id
        if bool(np.any(mask_w)):
            by_weather.append(
                {
                    "weathersit": w_id,
                    "label": w_name,
                    "count": _count_true(mask_w),
                    "mean_cnt": round(_scalar_float(np.mean(cnt_arr[mask_w])), 2),
                    "median_cnt": round(_scalar_float(np.median(cnt_arr[mask_w])), 2),
                }
            )

    workingday_comparison: list[dict[str, Any]] = []
    for w_flag, w_label in ((1, "Working Day"), (0, "Weekend / Holiday")):
        mask_wd: NDArray[np.bool_] = work_arr == w_flag
        if bool(np.any(mask_wd)):
            workingday_comparison.append(
                {
                    "workingday": w_flag,
                    "label": w_label,
                    "count": _count_true(mask_wd),
                    "mean_cnt": round(_scalar_float(np.mean(cnt_arr[mask_wd])), 2),
                    "mean_casual": round(_scalar_float(np.mean(casual_arr[mask_wd])), 2),
                    "mean_registered": round(_scalar_float(np.mean(reg_arr[mask_wd])), 2),
                }
            )

    top_hours = sorted(hourly_profile, key=lambda item: float(item["mean_cnt"]), reverse=True)[:5]

    mean_val = overall["mean"]
    std_val = overall["std"]
    anomaly_threshold = round(mean_val + 2.0 * std_val, 2)
    anomaly_records = [r for r in filtered if r.cnt > anomaly_threshold]
    anomaly_records_sorted = sorted(anomaly_records, key=lambda r: r.cnt, reverse=True)

    anomalies: dict[str, Any] = {
        "threshold": anomaly_threshold,
        "count": len(anomaly_records_sorted),
        "pct": round((len(anomaly_records_sorted) / total_filtered) * 100.0, 2),
        "samples": [
            {
                "dteday": r.dteday.isoformat(),
                "hr": r.hr,
                "cnt": r.cnt,
                "casual": r.casual,
                "registered": r.registered,
                "season": SEASON_LABELS.get(r.season, str(r.season)),
                "weather": WEATHER_LABELS.get(r.weathersit, str(r.weathersit)),
            }
            for r in anomaly_records_sorted[:10]
        ],
    }

    insights: list[str] = []
    if top_hours:
        peak = top_hours[0]
        insights.append(
            f"Peak rental demand occurs at {peak['label']} with an average of {peak['mean_cnt']} bikes/hour."
        )
    if by_season:
        best_season = max(by_season, key=lambda item: float(item["mean_cnt"]))
        insights.append(
            f"{best_season['label']} shows the highest average demand ({best_season['mean_cnt']} bikes/hour)."
        )
    insights.append(
        f"Registered riders account for {user_split['registered_pct']}% of total rentals "
        f"({user_split['registered_total']:,} vs. {user_split['casual_total']:,} casual)."
    )
    if anomalies["count"] > 0:
        insights.append(
            f"Detected {anomalies['count']} high-demand anomaly hours exceeding {anomaly_threshold} rentals/hour."
        )

    return {
        "status": "ok",
        "record_count": total_filtered,
        "total_records": len(records),
        "filters": config.to_dict(),
        "overall": overall,
        "user_split": user_split,
        "peak_cutoff": peak_cutoff,
        "low_cutoff": low_cutoff,
        "hourly_profile": hourly_profile,
        "by_season": by_season,
        "by_weather": by_weather,
        "workingday_comparison": workingday_comparison,
        "top_hours": top_hours,
        "anomalies": anomalies,
        "insights": insights,
    }