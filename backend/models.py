from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

SEASON_MONTHS: dict[int, tuple[int, ...]] = {
    1: (1, 2, 3),     # Spring
    2: (4, 5, 6),     # Summer
    3: (7, 8, 9),     # Fall
    4: (10, 11, 12),  # Winter
}


@dataclass(slots=True)
class HourlyRecord:
    instant: int
    dteday: date
    season: int
    yr: int
    mnth: int
    hr: int
    holiday: int
    weekday: int
    workingday: int
    weathersit: int
    temp: float
    atemp: float
    hum: float
    windspeed: float
    casual: int
    registered: int
    cnt: int


@dataclass(slots=True)
class DailyRecord:
    instant: int
    dteday: date
    season: int
    yr: int
    mnth: int
    holiday: int
    weekday: int
    workingday: int
    weathersit: int
    temp: float
    atemp: float
    hum: float
    windspeed: float
    casual: int
    registered: int
    cnt: int


@dataclass(slots=True)
class ValidationIssue:
    file_name: str
    row_number: int
    reason: str
    raw_row: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        """Serialize validation issue for API/log responses."""
        return {
            "file_name": self.file_name,
            "row_number": self.row_number,
            "reason": self.reason,
            "raw_row": self.raw_row,
        }


@dataclass(slots=True)
class CrosscheckDayResult:
    dteday: date
    hours_present: int
    hourly_cnt_mean: float
    hourly_cnt_max: int
    hourly_cnt_sum: int
    daily_cnt: int
    cnt_diff: int
    hourly_casual_sum: int
    daily_casual: int
    hourly_registered_sum: int
    daily_registered: int
    hourly_temp_mean: float
    daily_temp: float
    temp_diff: float
    is_complete_day: bool
    passed: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize daily crosscheck comparison to a plain dictionary."""
        return {
            "dteday": self.dteday.isoformat(),
            "hours_present": self.hours_present,
            "hourly_cnt_mean": self.hourly_cnt_mean,
            "hourly_cnt_max": self.hourly_cnt_max,
            "hourly_cnt_sum": self.hourly_cnt_sum,
            "daily_cnt": self.daily_cnt,
            "cnt_diff": self.cnt_diff,
            "hourly_casual_sum": self.hourly_casual_sum,
            "daily_casual": self.daily_casual,
            "hourly_registered_sum": self.hourly_registered_sum,
            "daily_registered": self.daily_registered,
            "hourly_temp_mean": self.hourly_temp_mean,
            "daily_temp": self.daily_temp,
            "temp_diff": self.temp_diff,
            "is_complete_day": self.is_complete_day,
            "passed": self.passed,
        }


@dataclass(slots=True)
class AnalysisConfig:
    season: int | None = None
    month: int | None = None
    workingday: int | None = None
    weathersit: int | None = None
    hour_start: int | None = None
    hour_end: int | None = None
    peak_percentile: float = 80.0
    low_percentile: float = 20.0

    def validate(self) -> None:
        """Validate filter and threshold parameters."""
        if self.season is not None and self.season not in SEASON_MONTHS:
            raise ValueError(f"Invalid season value: {self.season}. Must be between 1 and 4.")
        if self.month is not None and not (1 <= self.month <= 12):
            raise ValueError(f"Invalid month value: {self.month}. Must be between 1 and 12.")
        if self.season is not None and self.month is not None:
            allowed_months = SEASON_MONTHS[self.season]
            if self.month not in allowed_months:
                allowed_str = ", ".join(str(m) for m in allowed_months)
                raise ValueError(
                    f"Month {self.month} does not match season {self.season}. "
                    f"Allowed months: {allowed_str}."
                )
        if self.workingday is not None and self.workingday not in {0, 1}:
            raise ValueError(f"Invalid workingday value: {self.workingday}. Must be 0 or 1.")
        if self.weathersit is not None and self.weathersit not in {1, 2, 3, 4}:
            raise ValueError(f"Invalid weathersit value: {self.weathersit}. Must be between 1 and 4.")
        if self.hour_start is not None and not (0 <= self.hour_start <= 23):
            raise ValueError(f"Invalid hour_start value: {self.hour_start}. Must be between 0 and 23.")
        if self.hour_end is not None and not (0 <= self.hour_end <= 23):
            raise ValueError(f"Invalid hour_end value: {self.hour_end}. Must be between 0 and 23.")
        if (
            self.hour_start is not None
            and self.hour_end is not None
            and self.hour_start > self.hour_end
        ):
            raise ValueError(
                f"hour_start ({self.hour_start}) must be less than or equal to hour_end ({self.hour_end})."
            )
        if not (0.0 <= self.low_percentile <= 100.0):
            raise ValueError(f"low_percentile must be within [0, 100], got {self.low_percentile}.")
        if not (0.0 <= self.peak_percentile <= 100.0):
            raise ValueError(f"peak_percentile must be within [0, 100], got {self.peak_percentile}.")
        if self.low_percentile >= self.peak_percentile:
            raise ValueError(
                f"low_percentile ({self.low_percentile}) must be strictly less than "
                f"peak_percentile ({self.peak_percentile})."
            )

    def to_dict(self) -> dict[str, Any]:
        """Serialize configuration to a plain dictionary."""
        return {
            "season": self.season,
            "month": self.month,
            "workingday": self.workingday,
            "weathersit": self.weathersit,
            "hour_start": self.hour_start,
            "hour_end": self.hour_end,
            "peak_percentile": self.peak_percentile,
            "low_percentile": self.low_percentile,
        }