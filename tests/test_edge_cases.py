from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pytest

from backend.analyzer import run_analysis
from backend.crosscheck import crosscheck_hourly_vs_daily
from backend.models import AnalysisConfig, DailyRecord, HourlyRecord
from backend.validator import (
    load_daily_records,
    load_hourly_records,
    write_validation_log,
)
from backend.visualizer import generate_all_charts


def _make_hourly_record(
    *,
    instant: int = 1,
    dteday: date = date(2011, 1, 1),
    season: int = 1,
    hr: int = 8,
    casual: int = 10,
    registered: int = 40,
    temp: float = 0.24,
) -> HourlyRecord:
    return HourlyRecord(
        instant=instant,
        dteday=dteday,
        season=season,
        yr=0,
        mnth=dteday.month,
        hr=hr,
        holiday=0,
        weekday=dteday.weekday(),
        workingday=1,
        weathersit=1,
        temp=temp,
        atemp=temp,
        hum=0.5,
        windspeed=0.1,
        casual=casual,
        registered=registered,
        cnt=casual + registered,
    )


def _make_daily_record(
    *,
    instant: int = 1,
    dteday: date = date(2011, 1, 1),
    casual: int = 10,
    registered: int = 40,
    temp: float = 0.24,
) -> DailyRecord:
    return DailyRecord(
        instant=instant,
        dteday=dteday,
        season=1,
        yr=0,
        mnth=dteday.month,
        holiday=0,
        weekday=dteday.weekday(),
        workingday=1,
        weathersit=1,
        temp=temp,
        atemp=temp,
        hum=0.5,
        windspeed=0.1,
        casual=casual,
        registered=registered,
        cnt=casual + registered,
    )


# Test 1: Invalid AnalysisConfig parameters (including season-month mismatches) raise ValueError
@pytest.mark.parametrize(
    "config",
    [
        AnalysisConfig(season=5),
        AnalysisConfig(month=13),
        AnalysisConfig(season=1, month=6),   # June is not in Spring (1-3)
        AnalysisConfig(season=2, month=1),   # January is not in Summer (4-6)
        AnalysisConfig(season=3, month=12),  # December is not in Fall (7-9)
        AnalysisConfig(season=4, month=4),   # April is not in Winter (10-12)
        AnalysisConfig(workingday=2),
        AnalysisConfig(weathersit=0),
        AnalysisConfig(hour_start=18, hour_end=8),
        AnalysisConfig(low_percentile=85.0, peak_percentile=80.0),
    ],
)
def test_invalid_analysis_config_raises_value_error(config: AnalysisConfig) -> None:
    with pytest.raises(ValueError):
        config.validate()


# Test 2: Valid season-month combinations pass validation and filter properly
@pytest.mark.parametrize(
    ("season", "month", "sample_date"),
    [
        (1, 2, date(2011, 2, 15)),   # Spring -> Feb
        (2, 5, date(2011, 5, 15)),   # Summer -> May
        (3, 8, date(2011, 8, 15)),   # Fall   -> Aug
        (4, 11, date(2011, 11, 15)), # Winter -> Nov
    ],
)
def test_valid_season_month_combinations(season: int, month: int, sample_date: date) -> None:
    records = [_make_hourly_record(season=season, dteday=sample_date, hr=9, casual=15, registered=85)]
    config = AnalysisConfig(season=season, month=month)
    config.validate()

    result: dict[str, Any] = run_analysis(records, config)
    assert result["status"] == "ok"
    assert result["record_count"] == 1


# Test 3: Missing required CSV headers must raise ValueError
def test_missing_required_columns_raises_value_error(tmp_path: Path) -> None:
    bad_csv = tmp_path / "missing_cols.csv"
    bad_csv.write_text("instant,dteday,season\n1,2011-01-01,1\n", encoding="utf-8")

    with pytest.raises(ValueError, match="missing required hourly columns"):
        load_hourly_records(bad_csv)


# Test 4: Malformed / illogical rows are quarantined and logged without crashing
def test_invalid_rows_quarantined_and_logged(tmp_path: Path) -> None:
    header = (
        "instant,dteday,season,yr,mnth,hr,holiday,weekday,workingday,"
        "weathersit,temp,atemp,hum,windspeed,casual,registered,cnt\n"
    )
    valid_row = "1,2011-01-01,1,0,1,8,0,6,0,1,0.24,0.28,0.81,0.0,3,13,16\n"
    missing_val_row = "2,2011-01-01,1,0,1,,0,6,0,1,0.24,0.28,0.81,0.0,3,13,16\n"
    negative_cnt_row = "3,2011-01-01,1,0,1,9,0,6,0,1,0.24,0.28,0.81,0.0,-1,13,12\n"
    mismatch_sum_row = "4,2011-01-01,1,0,1,10,0,6,0,1,0.24,0.28,0.81,0.0,5,10,99\n"
    out_of_range_temp_row = "5,2011-01-01,1,0,1,11,0,6,0,1,1.50,0.28,0.81,0.0,5,10,15\n"

    csv_file = tmp_path / "dirty_hour.csv"
    csv_file.write_text(
        header
        + valid_row
        + missing_val_row
        + negative_cnt_row
        + mismatch_sum_row
        + out_of_range_temp_row,
        encoding="utf-8",
    )

    records, issues = load_hourly_records(csv_file)
    assert len(records) == 1
    assert len(issues) == 4

    log_file = tmp_path / "validation_errors.log"
    write_validation_log(issues, log_file)
    log_text = log_file.read_text(encoding="utf-8")
    assert "4 issue(s)" in log_text
    assert "Count mismatch" in log_text


# Test 5: Non-existent CSV files must raise FileNotFoundError
def test_nonexistent_csv_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_hourly_records(tmp_path / "does_not_exist_hour.csv")
    with pytest.raises(FileNotFoundError):
        load_daily_records(tmp_path / "does_not_exist_day.csv")


# Test 6: Empty filter result returns 'empty' status and charts still render safely
def test_empty_filter_result_handles_gracefully_and_renders_charts(tmp_path: Path) -> None:
    records = [_make_hourly_record(season=1, hr=8)]
    config = AnalysisConfig(season=4)  # No Winter records exist

    result: dict[str, Any] = run_analysis(records, config)
    assert result["status"] == "empty"
    assert result["record_count"] == 0

    charts_dir = tmp_path / "charts"
    chart_files: dict[str, str] = generate_all_charts(result, charts_dir)
    assert len(chart_files) >= 4
    for filename in chart_files.values():
        chart_path = charts_dir / filename
        assert chart_path.exists()
        assert chart_path.stat().st_size > 0


# Test 7: Cross-check detects count discrepancy, incomplete day, and hourly stats
def test_crosscheck_detects_mismatch_and_incomplete_day() -> None:
    day1 = date(2011, 1, 1)
    hourly = [
        _make_hourly_record(instant=1, dteday=day1, hr=0, casual=10, registered=20),
        _make_hourly_record(instant=2, dteday=day1, hr=1, casual=5, registered=15),
    ]
    # Hourly cnt values are 30 and 20 -> sum=50, mean=25.0, max=30 vs daily cnt=60
    daily = [_make_daily_record(instant=1, dteday=day1, casual=15, registered=45)]

    report: dict[str, Any] = crosscheck_hourly_vs_daily(hourly, daily, sample_days=10)
    assert report["status"] == "ok"
    assert report["days_checked"] == 1
    assert report["failed_days"] == 1
    assert report["all_passed"] is False

    results: list[dict[str, Any]] = report["results"]
    row: dict[str, Any] = results[0]
    assert row["hourly_cnt_sum"] == 50
    assert row["hourly_cnt_mean"] == 25.0
    assert row["hourly_cnt_max"] == 30
    assert row["cnt_diff"] == -10
    assert row["is_complete_day"] is False
    assert row["passed"] is False


# Test 8: Cross-check edge cases (invalid sample_days and non-overlapping dates)
def test_crosscheck_edge_cases() -> None:
    hourly = [_make_hourly_record(dteday=date(2011, 1, 1))]
    daily = [_make_daily_record(dteday=date(2011, 1, 2))]

    with pytest.raises(ValueError):
        crosscheck_hourly_vs_daily(hourly, daily, sample_days=0)

    empty_report: dict[str, Any] = crosscheck_hourly_vs_daily(hourly, daily, sample_days=10)
    assert empty_report["status"] == "empty"
    assert empty_report["days_checked"] == 0
    assert empty_report["all_passed"] is False