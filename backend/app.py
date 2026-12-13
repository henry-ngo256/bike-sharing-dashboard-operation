from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import sys
import traceback
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, cast

from flask import (
    Flask,
    Response,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from flask.typing import ResponseReturnValue
from werkzeug.middleware.proxy_fix import ProxyFix

ROOT_DIR = Path(__file__).resolve().parent.parent
IS_FROZEN = bool(getattr(sys, "frozen", False))
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", ROOT_DIR)) if IS_FROZEN else ROOT_DIR
RUNTIME_DIR = (
    (Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "BikeSharingDashboard")
    if IS_FROZEN
    else ROOT_DIR
)
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.analyzer import run_analysis
from backend.crosscheck import crosscheck_hourly_vs_daily
from backend.models import AnalysisConfig, DailyRecord, HourlyRecord, ValidationIssue
from backend.validator import (
    load_daily_records,
    load_hourly_records,
    write_validation_log,
)
from backend.visualizer import generate_all_charts

BUNDLE_DATA_DIR = BUNDLE_DIR / "data"
DATA_DIR = RUNTIME_DIR / "data"
OUTPUTS_DIR = RUNTIME_DIR / "outputs"
CHARTS_DIR = OUTPUTS_DIR / "charts"
FRONTEND_DIR = BUNDLE_DIR / "frontend"
ERROR_LOG_PATH = OUTPUTS_DIR / "validation_errors.log"
SUMMARY_PATH = OUTPUTS_DIR / "summary.txt"
ACCESS_LOG_DB_PATH = Path(
    os.environ.get("ACCESS_LOG_DB_PATH", str(DATA_DIR / "access_log.db"))
)

DATA_DIR.mkdir(parents=True, exist_ok=True)
CHARTS_DIR.mkdir(parents=True, exist_ok=True)

app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024  # 32 MB
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
)
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=8)
app.template_folder = str(FRONTEND_DIR)

proxy_fix_x_for = int(os.environ.get("PROXY_FIX_X_FOR", "0"))
if proxy_fix_x_for > 0:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxy_fix_x_for, x_proto=1)  # type: ignore[method-assign]

_hourly_records: list[HourlyRecord] = []
_daily_records: list[DailyRecord] = []
_validation_issues: list[ValidationIssue] = []
_source_name: str = ""
_last_analysis: dict[str, Any] | None = None
_dataset_version: int = 0
_analysis_cache: dict[tuple[Any, ...], dict[str, Any]] = {}
_chart_bytes_cache: dict[str, dict[str, bytes]] = {}
_crosscheck_cache: dict[tuple[int, int], dict[str, Any]] = {}
MAX_CACHE_ENTRIES: int = 24

LOGIN_WINDOW_MINUTES: int = 15


def _utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def _connect_access_log() -> sqlite3.Connection:
    """Open the SQLite access log database and ensure required tables exist."""
    ACCESS_LOG_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(ACCESS_LOG_DB_PATH), timeout=10.0)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip_address TEXT NOT NULL,
            visited_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS login_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip_address TEXT NOT NULL,
            attempted_at TEXT NOT NULL
        )
        """
    )
    connection.commit()
    return connection


def _record_visit(ip_address: str) -> None:
    """Record a dashboard page visit in the access log database."""
    timestamp = _utc_now().isoformat()
    with closing(_connect_access_log()) as connection:
        with connection:
            connection.execute(
                "INSERT INTO visits (ip_address, visited_at) VALUES (?, ?)",
                (ip_address, timestamp),
            )


def _admin_is_configured() -> bool:
    """Check whether admin credentials and Flask secret key are configured."""
    config = cast(dict[str, Any], app.config)
    secret_key = config.get("SECRET_KEY")
    username = os.environ.get("ADMIN_USERNAME", "")
    password = os.environ.get("ADMIN_PASSWORD", "")
    return bool(
        username
        and len(password) >= 12
        and isinstance(secret_key, str)
        and len(secret_key) >= 32
    )


def _admin_authenticated() -> bool:
    """Return True if the current session is authenticated as admin."""
    return bool(session.get("admin_authenticated"))


def _csrf_token() -> str:
    """Get or initialize the CSRF token stored in the current session."""
    existing = session.get("csrf_token")
    if isinstance(existing, str) and existing:
        return existing
    token = secrets.token_urlsafe(32)
    session["csrf_token"] = token
    return token


def _csrf_is_valid(provided_token: str | None) -> bool:
    """Validate a submitted CSRF token against the active session token."""
    expected = session.get("csrf_token")
    if not isinstance(expected, str) or not expected:
        return False
    if not provided_token:
        return False
    return hmac.compare_digest(expected, provided_token)


def _login_attempts_for_ip(ip_address: str) -> int:
    """Count recent failed admin login attempts for an IP within the rate-limit window."""
    cutoff = (_utc_now() - timedelta(minutes=LOGIN_WINDOW_MINUTES)).isoformat()
    with closing(_connect_access_log()) as connection:
        with connection:
            connection.execute(
                "DELETE FROM login_attempts WHERE attempted_at < ?",
                (cutoff,),
            )
            row: tuple[Any, ...] | None = connection.execute(
                "SELECT COUNT(*) FROM login_attempts WHERE ip_address = ?",
                (ip_address,),
            ).fetchone()
            return int(row[0]) if row is not None else 0


def _record_failed_login(ip_address: str) -> None:
    """Log a failed admin login attempt for rate-limiting."""
    timestamp = _utc_now().isoformat()
    with closing(_connect_access_log()) as connection:
        with connection:
            connection.execute(
                "INSERT INTO login_attempts (ip_address, attempted_at) VALUES (?, ?)",
                (ip_address, timestamp),
            )


def _clear_login_attempts(ip_address: str) -> None:
    """Clear failed login attempts for an IP after successful authentication."""
    with closing(_connect_access_log()) as connection:
        with connection:
            connection.execute(
                "DELETE FROM login_attempts WHERE ip_address = ?",
                (ip_address,),
            )


def _parse_optional_int(value: Any) -> int | None:
    """Parse an optional integer from JSON payload values."""
    if value is None or value == "" or value == "all" or value == "null":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float, str)):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _get_json_body() -> dict[str, Any]:
    """Safely extract a JSON object from the current Flask request."""
    raw_body: object = request.get_json(silent=True)
    if isinstance(raw_body, dict):
        return cast(dict[str, Any], raw_body)
    return {}


def _write_summary_txt(analysis: dict[str, Any], summary_path: Path) -> str:
    """Write a plain-text summary report and return its content."""
    overall: dict[str, Any] = cast(dict[str, Any], analysis.get("overall", {}))
    user_split: dict[str, Any] = cast(dict[str, Any], analysis.get("user_split", {}))
    insights: list[str] = [str(item) for item in analysis.get("insights", [])]

    lines: list[str] = [
        "BIKE-SHARING DEMAND ANALYSIS SUMMARY",
        "====================================",
        f"Source: {_source_name}",
        f"Filtered records: {int(analysis.get('record_count', 0)):,} / {int(analysis.get('total_records', 0)):,}",
        f"Mean rentals/hour: {float(overall.get('mean', 0.0)):.2f}",
        f"Median rentals/hour: {float(overall.get('median', 0.0)):.2f}",
        f"Registered share: {float(user_split.get('registered_pct', 0.0)):.2f}%",
        f"Casual share: {float(user_split.get('casual_pct', 0.0)):.2f}%",
        "",
        "Key Insights:",
    ]
    for item in insights:
        lines.append(f"- {item}")

    content = "\n".join(lines) + "\n"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(content, encoding="utf-8")
    return content


def _invalidate_dataset_caches() -> None:
    """Bump dataset version and clear derived analysis, chart, and crosscheck caches."""
    global _dataset_version
    _dataset_version += 1
    _analysis_cache.clear()
    _chart_bytes_cache.clear()
    _crosscheck_cache.clear()


def _ensure_hourly_loaded(force_reload: bool = False) -> list[HourlyRecord]:
    """Load and validate hourly dataset if not already cached in memory."""
    global _hourly_records, _validation_issues, _source_name
    if not force_reload and _hourly_records:
        return _hourly_records

    default_csv = BUNDLE_DATA_DIR / "hour.csv"
    loaded_records: list[HourlyRecord]
    issues: list[ValidationIssue]
    loaded_records, issues = load_hourly_records(default_csv)
    source_name: str = default_csv.name

    _hourly_records = loaded_records
    _validation_issues = issues
    _source_name = source_name
    _invalidate_dataset_caches()
    write_validation_log(issues, ERROR_LOG_PATH)
    return _hourly_records


def _ensure_daily_loaded(force_reload: bool = False) -> list[DailyRecord]:
    """Load and validate daily dataset if not already cached in memory."""
    global _daily_records
    if not force_reload and _daily_records:
        return _daily_records

    default_csv = BUNDLE_DATA_DIR / "day.csv"
    daily_loaded: list[DailyRecord]
    daily_loaded, _ = load_daily_records(default_csv)
    _daily_records = daily_loaded
    return _daily_records


@app.before_request
def log_dashboard_page_view() -> None:
    """Record dashboard page views without collecting unrelated request data."""
    if request.path == "/" and request.method == "GET":
        _record_visit(request.remote_addr or "unknown")


@app.after_request
def prevent_admin_response_caching(response: Response) -> Response:
    if request.path.startswith("/admin") or request.path.startswith("/api/admin/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/", methods=["GET"])
def index() -> Response:
    """Serve the frontend single-page application."""
    return send_from_directory(str(FRONTEND_DIR), "index.html")


@app.route("/admin", methods=["GET"])
def admin_page() -> ResponseReturnValue:
    """Serve the private visitor log page or its login form."""
    if not _admin_is_configured():
        return render_template("admin-login.html", setup_required=True), 503
    if _admin_authenticated():
        return render_template("admin.html", csrf_token=_csrf_token())
    return render_template(
        "admin-login.html",
        setup_required=False,
        csrf_token=_csrf_token(),
    )


@app.route("/admin/login", methods=["POST"])
def admin_login() -> ResponseReturnValue:
    """Authenticate the single admin account using configured credentials."""
    if not _admin_is_configured():
        return render_template("admin-login.html", setup_required=True), 503
    if not _csrf_is_valid(request.form.get("csrf_token")):
        return render_template(
            "admin-login.html",
            setup_required=False,
            csrf_token=_csrf_token(),
            error="Phiên đăng nhập hết hạn. Hãy tải lại trang.",
        ), 400

    client_ip = request.remote_addr or "unknown"
    try:
        if _login_attempts_for_ip(client_ip) >= 5:
            return (
                render_template(
                    "admin-login.html",
                    setup_required=False,
                    csrf_token=_csrf_token(),
                    error="Quá nhiều lần đăng nhập không thành công. Hãy thử lại sau 15 phút.",
                ),
                429,
                {"Retry-After": "900"},
            )
    except (OSError, sqlite3.Error):
        app.logger.exception("Could not check admin login rate limit")
        return jsonify({"status": "error", "message": "Login is temporarily unavailable."}), 503

    username = os.environ["ADMIN_USERNAME"]
    password = os.environ["ADMIN_PASSWORD"]
    valid_username = hmac.compare_digest(username, request.form.get("username", ""))
    valid_password = hmac.compare_digest(password, request.form.get("password", ""))
    if not (valid_username and valid_password):
        try:
            _record_failed_login(client_ip)
        except (OSError, sqlite3.Error):
            app.logger.exception("Could not record failed admin login")
            return jsonify({"status": "error", "message": "Login is temporarily unavailable."}), 503
        return render_template(
            "admin-login.html",
            setup_required=False,
            csrf_token=_csrf_token(),
            error="Tên đăng nhập hoặc mật khẩu không đúng.",
        ), 401

    try:
        _clear_login_attempts(client_ip)
    except (OSError, sqlite3.Error):
        app.logger.exception("Could not clear admin login attempts")
        return jsonify({"status": "error", "message": "Login is temporarily unavailable."}), 503

    session.clear()
    session["admin_authenticated"] = True
    session["csrf_token"] = secrets.token_urlsafe(32)
    session.permanent = True
    return redirect(url_for("admin_page"))


@app.route("/admin/logout", methods=["POST"])
def admin_logout() -> ResponseReturnValue:
    if not _admin_authenticated():
        return jsonify({"status": "error", "message": "Authentication required."}), 401
    if not _csrf_is_valid(request.form.get("csrf_token")):
        return jsonify({"status": "error", "message": "Invalid CSRF token."}), 400
    session.clear()
    return redirect(url_for("admin_page"))


@app.route("/api/admin/visits", methods=["GET", "DELETE"])
def admin_visits() -> Response | tuple[Response, int]:
    """List grouped dashboard visitor IPs or clear the visit history."""
    if not _admin_authenticated():
        return jsonify({"status": "error", "message": "Authentication required."}), 401
    if request.method == "DELETE" and not _csrf_is_valid(
        request.headers.get("X-CSRF-Token")
    ):
        return jsonify({"status": "error", "message": "Invalid CSRF token."}), 400

    try:
        with closing(_connect_access_log()) as connection:
            with connection:
                if request.method == "DELETE":
                    connection.execute("DELETE FROM visits")
                    return jsonify({"status": "ok"})
                total_visits = connection.execute(
                    "SELECT COUNT(*) FROM visits"
                ).fetchone()[0]
                unique_ips = connection.execute(
                    "SELECT COUNT(DISTINCT ip_address) FROM visits"
                ).fetchone()[0]
                rows = connection.execute(
                    """
                    SELECT ip_address, COUNT(*) AS visit_count,
                           MIN(visited_at) AS first_visit, MAX(visited_at) AS last_visit
                    FROM visits
                    GROUP BY ip_address
                    ORDER BY last_visit DESC
                    LIMIT 500
                    """
                ).fetchall()
    except (OSError, sqlite3.Error):
        app.logger.exception("Could not read dashboard visitor IPs")
        return jsonify({"status": "error", "message": "Unable to read visitor logs."}), 500

    return jsonify(
        {
            "status": "ok",
            "total_visits": total_visits,
            "unique_ips": unique_ips,
            "visitors": [
                {
                    "ip_address": row[0],
                    "visit_count": row[1],
                    "first_visit": row[2],
                    "last_visit": row[3],
                }
                for row in rows
            ],
        }
    )


@app.route("/api/health", methods=["GET"])
def health() -> Response | tuple[Response, int]:
    """Return service health and currently loaded dataset info."""
    try:
        records: list[HourlyRecord] = _ensure_hourly_loaded()
        return jsonify(
            {
                "status": "ok",
                "source": _source_name,
                "record_count": len(records),
                "validation_issues_count": len(_validation_issues),
            }
        )
    except Exception as exc:
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/analyze", methods=["POST"])
def analyze() -> Response | tuple[Response, int]:
    """Run demand analysis, generate charts, and write summary report."""
    global _last_analysis
    try:
        records: list[HourlyRecord] = _ensure_hourly_loaded()
        body: dict[str, Any] = _get_json_body()

        raw_peak: Any = body.get("peak_percentile", 80.0)
        peak_percentile: float = (
            float(raw_peak) if isinstance(raw_peak, (int, float, str)) else 80.0
        )
        peak_percentile = max(50.0, min(99.0, peak_percentile))

        raw_low: Any = body.get("low_percentile", 20.0)
        low_percentile: float = (
            float(raw_low) if isinstance(raw_low, (int, float, str)) else 20.0
        )
        low_percentile = max(1.0, min(peak_percentile - 1.0, low_percentile))

        hour_start: int | None = _parse_optional_int(body.get("hour_start"))
        hour_end: int | None = _parse_optional_int(body.get("hour_end"))
        if hour_start is not None:
            hour_start = max(0, min(23, hour_start))
        if hour_end is not None:
            hour_end = max(0, min(23, hour_end))
        if hour_start is not None and hour_end is not None and hour_start > hour_end:
            hour_start, hour_end = hour_end, hour_start

        config = AnalysisConfig(
            season=_parse_optional_int(body.get("season")),
            month=_parse_optional_int(body.get("month")),
            workingday=_parse_optional_int(body.get("workingday")),
            weathersit=_parse_optional_int(body.get("weathersit")),
            hour_start=hour_start,
            hour_end=hour_end,
            peak_percentile=peak_percentile,
            low_percentile=low_percentile,
        )

        cache_key: tuple[Any, ...] = (
            _dataset_version,
            config.season,
            config.month,
            config.workingday,
            config.weathersit,
            config.hour_start,
            config.hour_end,
            config.peak_percentile,
            config.low_percentile,
        )
        cached_analysis = _analysis_cache.get(cache_key)
        if cached_analysis is not None:
            _last_analysis = cached_analysis
            return jsonify(cached_analysis)

        analysis: dict[str, Any] = run_analysis(records, config)
        chart_files: dict[str, str] = generate_all_charts(analysis, CHARTS_DIR)
        chart_key = hashlib.sha1(repr(cache_key).encode("utf-8")).hexdigest()[:12]
        chart_urls: dict[str, str] = {
            key: f"/api/charts/{filename}?k={chart_key}"
            for key, filename in chart_files.items()
        }

        if len(_chart_bytes_cache) >= MAX_CACHE_ENTRIES:
            _chart_bytes_cache.pop(next(iter(_chart_bytes_cache)))
        _chart_bytes_cache[chart_key] = {
            filename: (CHARTS_DIR / filename).read_bytes()
            for filename in chart_files.values()
        }

        _write_summary_txt(analysis, SUMMARY_PATH)

        analysis["charts"] = chart_urls
        analysis["source"] = _source_name
        analysis["validation_issues_count"] = len(_validation_issues)
        analysis["summary_url"] = "/api/report/summary"
        analysis["error_log_url"] = "/api/report/errors"

        if len(_analysis_cache) >= MAX_CACHE_ENTRIES:
            _analysis_cache.pop(next(iter(_analysis_cache)))
        _analysis_cache[cache_key] = analysis
        _last_analysis = analysis

        return jsonify(analysis)
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    except Exception as exc:
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/crosscheck", methods=["GET"])
def crosscheck() -> Response | tuple[Response, int]:
    """Cross-check hour.csv against day.csv over N sampled days."""
    try:
        days_param: int | None = request.args.get("days", type=int)
        sample_days: int = days_param if days_param is not None else 10
        sample_days = max(1, min(365, sample_days))

        hourly_records: list[HourlyRecord] = _ensure_hourly_loaded()
        daily_records: list[DailyRecord] = _ensure_daily_loaded()
        crosscheck_key = (_dataset_version, sample_days)
        cached_report = _crosscheck_cache.get(crosscheck_key)
        if cached_report is not None:
            return jsonify(cached_report)

        report: dict[str, Any] = crosscheck_hourly_vs_daily(
            hourly_records, daily_records, sample_days=sample_days
        )
        if len(_crosscheck_cache) >= MAX_CACHE_ENTRIES:
            _crosscheck_cache.pop(next(iter(_crosscheck_cache)))
        _crosscheck_cache[crosscheck_key] = report
        return jsonify(report)
    except FileNotFoundError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 404
    except Exception as exc:
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/upload", methods=["POST"])
def upload_dataset() -> Response | tuple[Response, int]:
    """Upload a custom CSV dataset and replace the active in-memory records."""
    global _hourly_records, _validation_issues, _source_name
    try:
        file = request.files.get("file")
        if file is None:
            return jsonify({"status": "error", "message": "No file field provided."}), 400

        raw_filename: str = (file.filename or "").strip()
        if not raw_filename:
            return jsonify({"status": "error", "message": "Empty filename."}), 400
        if not raw_filename.lower().endswith(".csv"):
            return jsonify({"status": "error", "message": "Only .csv files are supported."}), 400

        safe_name: str = Path(raw_filename).name
        save_path: Path = DATA_DIR / f"uploaded_{safe_name}"
        file.save(str(save_path))

        uploaded_records: list[HourlyRecord]
        issues: list[ValidationIssue]
        uploaded_records, issues = load_hourly_records(save_path)
        write_validation_log(issues, ERROR_LOG_PATH)

        if not uploaded_records:
            return jsonify(
                {
                    "status": "error",
                    "message": "Uploaded CSV contains no valid bike-sharing rows.",
                    "validation_issues_count": len(issues),
                }
            ), 400

        _hourly_records = uploaded_records
        _validation_issues = issues
        _source_name = safe_name
        _invalidate_dataset_caches()

        return jsonify(
            {
                "status": "ok",
                "source": safe_name,
                "record_count": len(uploaded_records),
                "validation_issues_count": len(issues),
            }
        )
    except Exception as exc:
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/charts/<path:filename>", methods=["GET"])
def serve_chart(filename: str) -> ResponseReturnValue:
    """Serve generated chart PNG files, using cached bytes when a key is provided."""
    chart_key = request.args.get("k")
    if chart_key:
        cached_bundle = _chart_bytes_cache.get(chart_key)
        if cached_bundle and filename in cached_bundle:
            return Response(
                cached_bundle[filename],
                mimetype="image/png",
                headers={"Cache-Control": "public, max-age=300"},
            )
    return send_from_directory(str(CHARTS_DIR), filename)


@app.route("/api/report/summary", methods=["GET"])
def download_summary() -> ResponseReturnValue:
    """Download the generated text summary report."""
    if not SUMMARY_PATH.exists():
        return jsonify({"status": "error", "message": "Summary report not generated yet."}), 404
    return send_from_directory(str(OUTPUTS_DIR), SUMMARY_PATH.name, as_attachment=True)


@app.route("/api/report/errors", methods=["GET"])
def download_error_log() -> ResponseReturnValue:
    """Download the validation error log."""
    if not ERROR_LOG_PATH.exists():
        return jsonify({"status": "error", "message": "Validation error log not generated yet."}), 404
    return send_from_directory(str(OUTPUTS_DIR), ERROR_LOG_PATH.name, as_attachment=True)


if __name__ == "__main__":
    _ensure_hourly_loaded()
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5001")),
        debug=os.environ.get("FLASK_DEBUG", "0") == "1",
    )