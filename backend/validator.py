from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from backend.models import DailyRecord, HourlyRecord, ValidationIssue

HOURLY_REQUIRED_COLUMNS: frozenset[str] = frozenset(
    {
        "instant",
        "dteday",
        "season",
        "yr",
        "mnth",
        "hr",
        "holiday",
        "weekday",
        "workingday",
        "weathersit",
        "temp",
        "atemp",
        "hum",
        "windspeed",
        "casual",
        "registered",
        "cnt",
    }
)

DAILY_REQUIRED_COLUMNS: frozenset[str] = HOURLY_REQUIRED_COLUMNS - {"hr"}


def _clean_row(raw: dict[str | None, str | None]) -> dict[str, str]:
    """Normalize a csv.DictReader row into a strict dict[str, str]."""
    cleaned: dict[str, str] = {}
    for key, value in raw.items():
        if key is None:
            continue
        cleaned[key.strip()] = (value or "").strip()
    return cleaned


def _parse_int(row: dict[str, str], field: str, min_val: int, max_val: int | None = None) -> int:
    """Parse an integer field and enforce inclusive bounds."""
    raw = row.get(field, "")
    if raw == "":
        raise ValueError(f"Missing required integer field '{field}'.")
    try:
        val = int(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid integer for '{field}': '{raw}'.") from exc
    if val < min_val or (max_val is not None and val > max_val):
        bound_str = f"[{min_val}, {max_val}]" if max_val is not None else f">= {min_val}"
        raise ValueError(f"Field '{field}' out of range {bound_str}: {val}.")
    return val


def _parse_float(row: dict[str, str], field: str, min_val: float, max_val: float) -> float:
    """Parse a float field and enforce inclusive bounds."""
    raw = row.get(field, "")
    if raw == "":
        raise ValueError(f"Missing required float field '{field}'.")
    try:
        val = float(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid float for '{field}': '{raw}'.") from exc
    if val < min_val or val > max_val:
        raise ValueError(f"Field '{field}' out of range [{min_val}, {max_val}]: {val}.")
    return val


def _parse_date(row: dict[str, str], field: str = "dteday") -> date:
    """Parse an ISO YYYY-MM-DD date string."""
    raw = row.get(field, "")
    if raw == "":
        raise ValueError(f"Missing required date field '{field}'.")
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO date for '{field}': '{raw}'.") from exc


def _validate_common_fields(row: dict[str, str]) -> tuple[
    int,
    date,
    int,
    int,
    int,
    int,
    int,
    int,
    int,
    float,
    float,
    float,
    float,
    int,
    int,
    int,
]:
    """Validate fields shared between hourly and daily bike-sharing CSV files."""
    instant = _parse_int(row, "instant", 1)
    dteday = _parse_date(row, "dteday")
    season = _parse_int(row, "season", 1, 4)
    yr = _parse_int(row, "yr", 0, 1)
    mnth = _parse_int(row, "mnth", 1, 12)
    holiday = _parse_int(row, "holiday", 0, 1)
    weekday = _parse_int(row, "weekday", 0, 6)
    workingday = _parse_int(row, "workingday", 0, 1)
    weathersit = _parse_int(row, "weathersit", 1, 4)

    temp = _parse_float(row, "temp", 0.0, 1.0)
    atemp = _parse_float(row, "atemp", 0.0, 1.0)
    hum = _parse_float(row, "hum", 0.0, 1.0)
    windspeed = _parse_float(row, "windspeed", 0.0, 1.0)

    casual = _parse_int(row, "casual", 0)
    registered = _parse_int(row, "registered", 0)
    cnt = _parse_int(row, "cnt", 0)

    if casual + registered != cnt:
        raise ValueError(
            f"Count mismatch: casual ({casual}) + registered ({registered}) != cnt ({cnt})."
        )

    return (
        instant,
        dteday,
        season,
        yr,
        mnth,
        holiday,
        weekday,
        workingday,
        weathersit,
        temp,
        atemp,
        hum,
        windspeed,
        casual,
        registered,
        cnt,
    )


def load_hourly_records(csv_path: Path) -> tuple[list[HourlyRecord], list[ValidationIssue]]:
    """Load and validate an hourly bike-sharing CSV file."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Hourly dataset not found: {csv_path}")

    records: list[HourlyRecord] = []
    issues: list[ValidationIssue] = []

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = {h.strip() for h in (reader.fieldnames or []) if h}
        missing = sorted(HOURLY_REQUIRED_COLUMNS - headers)
        if missing:
            raise ValueError(
                f"CSV '{csv_path.name}' is missing required hourly columns: {', '.join(missing)}"
            )

        for row_number, raw in enumerate(reader, start=2):
            cleaned = _clean_row(raw)
            try:
                (
                    instant,
                    dteday,
                    season,
                    yr,
                    mnth,
                    holiday,
                    weekday,
                    workingday,
                    weathersit,
                    temp,
                    atemp,
                    hum,
                    windspeed,
                    casual,
                    registered,
                    cnt,
                ) = _validate_common_fields(cleaned)
                hr = _parse_int(cleaned, "hr", 0, 23)
                records.append(
                    HourlyRecord(
                        instant=instant,
                        dteday=dteday,
                        season=season,
                        yr=yr,
                        mnth=mnth,
                        hr=hr,
                        holiday=holiday,
                        weekday=weekday,
                        workingday=workingday,
                        weathersit=weathersit,
                        temp=temp,
                        atemp=atemp,
                        hum=hum,
                        windspeed=windspeed,
                        casual=casual,
                        registered=registered,
                        cnt=cnt,
                    )
                )
            except ValueError as exc:
                issues.append(
                    ValidationIssue(
                        file_name=csv_path.name,
                        row_number=row_number,
                        reason=str(exc),
                        raw_row=cleaned,
                    )
                )

    return records, issues


def load_daily_records(csv_path: Path) -> tuple[list[DailyRecord], list[ValidationIssue]]:
    """Load and validate a daily bike-sharing CSV file."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Daily dataset not found: {csv_path}")

    records: list[DailyRecord] = []
    issues: list[ValidationIssue] = []

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = {h.strip() for h in (reader.fieldnames or []) if h}
        missing = sorted(DAILY_REQUIRED_COLUMNS - headers)
        if missing:
            raise ValueError(
                f"CSV '{csv_path.name}' is missing required daily columns: {', '.join(missing)}"
            )

        for row_number, raw in enumerate(reader, start=2):
            cleaned = _clean_row(raw)
            try:
                (
                    instant,
                    dteday,
                    season,
                    yr,
                    mnth,
                    holiday,
                    weekday,
                    workingday,
                    weathersit,
                    temp,
                    atemp,
                    hum,
                    windspeed,
                    casual,
                    registered,
                    cnt,
                ) = _validate_common_fields(cleaned)
                records.append(
                    DailyRecord(
                        instant=instant,
                        dteday=dteday,
                        season=season,
                        yr=yr,
                        mnth=mnth,
                        holiday=holiday,
                        weekday=weekday,
                        workingday=workingday,
                        weathersit=weathersit,
                        temp=temp,
                        atemp=atemp,
                        hum=hum,
                        windspeed=windspeed,
                        casual=casual,
                        registered=registered,
                        cnt=cnt,
                    )
                )
            except ValueError as exc:
                issues.append(
                    ValidationIssue(
                        file_name=csv_path.name,
                        row_number=row_number,
                        reason=str(exc),
                        raw_row=cleaned,
                    )
                )

    return records, issues


def write_validation_log(issues: list[ValidationIssue], log_path: Path) -> Path:
    """Write validation issues to a text log file inside outputs/."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if not issues:
        log_path.write_text("No validation issues detected.\n", encoding="utf-8")
        return log_path

    lines: list[str] = [
        f"VALIDATION ERROR LOG ({len(issues)} issue(s))",
        "============================================",
    ]
    for issue in issues:
        lines.append(
            f"[{issue.file_name} | Line {issue.row_number}] {issue.reason} | Raw={issue.raw_row}"
        )

    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return log_path