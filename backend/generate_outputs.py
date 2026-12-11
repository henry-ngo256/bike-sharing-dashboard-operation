from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.analyzer import run_analysis
from backend.crosscheck import crosscheck_hourly_vs_daily
from backend.models import AnalysisConfig
from backend.validator import (
    load_daily_records,
    load_hourly_records,
    write_validation_log,
)
from backend.visualizer import generate_all_charts

DATA_DIR = ROOT_DIR / "data"
OUTPUTS_DIR = ROOT_DIR / "outputs"
CHARTS_DIR = OUTPUTS_DIR / "charts"


def write_summary_report(
    analysis: dict[str, Any],
    crosscheck_report: dict[str, Any],
    hourly_issues_count: int,
    daily_issues_count: int,
    output_path: Path,
) -> Path:
    """Write a comprehensive plain-text summary report to outputs/summary.txt."""
    overall: dict[str, Any] = analysis.get("overall", {})
    user_split: dict[str, Any] = analysis.get("user_split", {})
    anomalies: dict[str, Any] = analysis.get("anomalies", {})
    hourly_profile: list[dict[str, Any]] = analysis.get("hourly_profile", [])
    by_season: list[dict[str, Any]] = analysis.get("by_season", [])
    by_weather: list[dict[str, Any]] = analysis.get("by_weather", [])
    insights: list[str] = [str(item) for item in analysis.get("insights", [])]

    peak_hours = [str(h["label"]) for h in hourly_profile if bool(h.get("is_peak"))]
    low_hours = [str(h["label"]) for h in hourly_profile if bool(h.get("is_low"))]

    lines: list[str] = [
        "======================================================================",
        "           BIKE-SHARING DEMAND ANALYSIS - SUMMARY REPORT              ",
        "======================================================================",
        "",
        "1. DATASET & VALIDATION OVERVIEW",
        f"   - Valid hourly records analyzed : {int(analysis.get('record_count', 0)):,} / {int(analysis.get('total_records', 0)):,}",
        f"   - Hourly validation issues      : {hourly_issues_count}",
        f"   - Daily validation issues       : {daily_issues_count}",
        f"   - Total rentals (cnt)           : {int(float(overall.get('sum', 0.0))):,}",
        "",
        "2. DESCRIPTIVE STATISTICS (RENTALS PER HOUR)",
        f"   - Mean   : {float(overall.get('mean', 0.0)):.2f}",
        f"   - Median : {float(overall.get('median', 0.0)):.2f}",
        f"   - Std    : {float(overall.get('std', 0.0)):.2f}",
        f"   - Min/Max: {float(overall.get('min', 0.0)):.0f} / {float(overall.get('max', 0.0)):.0f}",
        f"   - P25/P75/P90: {float(overall.get('p25', 0.0)):.2f} / "
        f"{float(overall.get('p75', 0.0)):.2f} / {float(overall.get('p90', 0.0)):.2f}",
        "",
        "3. PEAK & LOW DEMAND PERIODS",
        f"   - Peak threshold (>= {float(analysis.get('peak_cutoff', 0.0)):.2f} bikes/hr): "
        f"{', '.join(peak_hours) if peak_hours else 'N/A'}",
        f"   - Low threshold  (<= {float(analysis.get('low_cutoff', 0.0)):.2f} bikes/hr): "
        f"{', '.join(low_hours) if low_hours else 'N/A'}",
        f"   - Anomalies (> {float(anomalies.get('threshold', 0.0)):.2f} bikes/hr): "
        f"{int(anomalies.get('count', 0))} hours ({float(anomalies.get('pct', 0.0)):.2f}%)",
        "",
        "4. RIDER SEGMENTATION (CASUAL VS. REGISTERED)",
        f"   - Registered: {int(user_split.get('registered_total', 0)):,} rides "
        f"({float(user_split.get('registered_pct', 0.0)):.2f}%, mean {float(user_split.get('registered_mean', 0.0)):.2f}/hr)",
        f"   - Casual    : {int(user_split.get('casual_total', 0)):,} rides "
        f"({float(user_split.get('casual_pct', 0.0)):.2f}%, mean {float(user_split.get('casual_mean', 0.0)):.2f}/hr)",
        "",
        "5. SEASONAL BREAKDOWN",
    ]
    for s_item in by_season:
        lines.append(
            f"   - {str(s_item['label']):<8}: mean={float(s_item['mean_cnt']):>6.2f}/hr | "
            f"median={float(s_item['median_cnt']):>6.2f} | total={int(s_item['total_cnt']):>9,}"
        )

    lines.append("")
    lines.append("6. WEATHER IMPACT")
    for w_item in by_weather:
        lines.append(
            f"   - {str(w_item['label']):<24}: mean={float(w_item['mean_cnt']):>6.2f}/hr "
            f"(n={int(w_item['count']):,})"
        )

    lines.extend(
        [
            "",
            "7. CROSS-CHECK VALIDATION (HOUR.CSV VS. DAY.CSV)",
            f"   - Sampled dates checked : {int(crosscheck_report.get('days_checked', 0))}",
            f"   - Passed / Failed       : {int(crosscheck_report.get('passed_days', 0))} / "
            f"{int(crosscheck_report.get('failed_days', 0))}",
            f"   - Overall status        : {'ALL PASSED' if bool(crosscheck_report.get('all_passed')) else 'MISMATCH FOUND'}",
            "",
            "8. KEY INSIGHTS",
        ]
    )
    for insight in insights:
        lines.append(f"   * {insight}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_path


def write_crosscheck_tables(
    crosscheck_report: dict[str, Any],
    csv_path: Path,
    md_path: Path,
) -> tuple[Path, Path]:
    """Export the 10-day cross-check comparison table as both CSV and Markdown."""
    rows: list[dict[str, Any]] = crosscheck_report.get("results", [])
    fieldnames: list[str] = [
        "dteday",
        "hours_present",
        "hourly_cnt_mean",
        "hourly_cnt_max",
        "hourly_cnt_sum",
        "daily_cnt",
        "cnt_diff",
        "hourly_casual_sum",
        "daily_casual",
        "hourly_registered_sum",
        "daily_registered",
        "hourly_temp_mean",
        "daily_temp",
        "temp_diff",
        "is_complete_day",
        "passed",
    ]

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})

    md_lines: list[str] = [
        "# Cross-Check Validation Table (`hour.csv` vs. `day.csv`)",
        "",
        f"- **Dates checked:** {int(crosscheck_report.get('days_checked', 0))}",
        f"- **Passed / Failed:** {int(crosscheck_report.get('passed_days', 0))} / "
        f"{int(crosscheck_report.get('failed_days', 0))}",
        f"- **Temperature tolerance (normalized `[0, 1]`):** "
        f"{float(crosscheck_report.get('temp_tolerance', 0.05)):.2f}",
        "",
        "| Date | Hours | Hourly Avg / Peak | Hourly Sum (`cnt`) | Daily (`cnt`) | Diff | Hourly Temp (norm) | Daily Temp (norm) | Temp Diff | Status |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for row in rows:
        status_text = "PASS" if bool(row.get("passed")) else "FAIL"
        md_lines.append(
            f"| {row['dteday']} | {int(row['hours_present'])}/24 | "
            f"{float(row.get('hourly_cnt_mean', 0.0)):.1f} / {int(row.get('hourly_cnt_max', 0))} | "
            f"{int(row['hourly_cnt_sum']):,} | {int(row['daily_cnt']):,} | "
            f"{int(row['cnt_diff']):+d} | {float(row['hourly_temp_mean']):.4f} | "
            f"{float(row['daily_temp']):.4f} | {float(row['temp_diff']):.4f} | {status_text} |"
        )

    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return csv_path, md_path


def generate_all_outputs(sample_days: int = 10) -> dict[str, Any]:
    """Run the full offline pipeline and populate the outputs/ directory."""
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    hourly_records, hourly_issues = load_hourly_records(DATA_DIR / "hour.csv")
    daily_records, daily_issues = load_daily_records(DATA_DIR / "day.csv")

    all_issues = hourly_issues + daily_issues
    log_path = write_validation_log(all_issues, OUTPUTS_DIR / "validation_errors.log")

    config = AnalysisConfig()
    analysis = run_analysis(hourly_records, config)
    charts = generate_all_charts(analysis, CHARTS_DIR)

    crosscheck_report = crosscheck_hourly_vs_daily(
        hourly_records,
        daily_records,
        sample_days=sample_days,
    )
    crosscheck_csv, crosscheck_md = write_crosscheck_tables(
        crosscheck_report,
        OUTPUTS_DIR / "crosscheck_10_days.csv",
        OUTPUTS_DIR / "crosscheck_10_days.md",
    )

    summary_path = write_summary_report(
        analysis=analysis,
        crosscheck_report=crosscheck_report,
        hourly_issues_count=len(hourly_issues),
        daily_issues_count=len(daily_issues),
        output_path=OUTPUTS_DIR / "summary.txt",
    )

    return {
        "charts": charts,
        "summary_path": str(summary_path),
        "validation_log_path": str(log_path),
        "crosscheck_csv_path": str(crosscheck_csv),
        "crosscheck_md_path": str(crosscheck_md),
        "days_checked": int(crosscheck_report.get("days_checked", 0)),
        "all_passed": bool(crosscheck_report.get("all_passed", False)),
    }


if __name__ == "__main__":
    result = generate_all_outputs(sample_days=10)
    print("Generated all required outputs successfully:")
    print(f" - Charts ({len(result['charts'])}): {CHARTS_DIR}")
    print(f" - Summary text     : {result['summary_path']}")
    print(f" - Cross-check CSV  : {result['crosscheck_csv_path']}")
    print(f" - Cross-check MD   : {result['crosscheck_md_path']}")
    print(f" - Validation log   : {result['validation_log_path']}")
    print(
        f" - Cross-check stat : {result['days_checked']} days checked | "
        f"all_passed={result['all_passed']}"
    )