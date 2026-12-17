from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pytest
from flask.testing import FlaskClient

import backend.app as app_module


def _make_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FlaskClient:
    monkeypatch.setenv("ADMIN_USERNAME", "dashboard-admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "a-strong-test-password")
    monkeypatch.setattr(
        app_module,
        "LOGIN_ATTEMPTS_DB_PATH",
        tmp_path / "login-attempts.sqlite3",
    )
    monkeypatch.setitem(app_module.app.config, "SECRET_KEY", "s" * 64)
    monkeypatch.setitem(app_module.app.config, "TESTING", True)
    return app_module.app.test_client()


def _csrf_token(response_text: str) -> str:
    match = re.search(r'(?:name="csrf_token" value="|name="csrf-token" content=")([^"]+)', response_text)
    assert match is not None
    return match.group(1)


def test_dashboard_does_not_collect_or_expose_visitor_ips(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _make_client(tmp_path, monkeypatch)
    dashboard = client.get("/", environ_base={"REMOTE_ADDR": "203.0.113.8"})
    assert dashboard.status_code == 200
    assert b"visitor-privacy-notice" not in dashboard.data
    assert b"Admin / IP Logs" not in dashboard.data
    assert not app_module.LOGIN_ATTEMPTS_DB_PATH.exists()

    assert client.get("/api/admin/visits").status_code == 404

    login_page = client.get("/admin")
    token = _csrf_token(login_page.get_data(as_text=True))
    login = client.post(
        "/admin/login",
        data={
            "csrf_token": token,
            "username": "dashboard-admin",
            "password": "a-strong-test-password",
        },
    )
    assert login.status_code == 302
    assert login.headers["Location"].endswith("/admin")

    admin_page = client.get("/admin")
    assert admin_page.status_code == 200
    assert b"upload CSV datasets" in admin_page.data
    assert b"IP" not in admin_page.data

    logout = client.post(
        "/admin/logout",
        data={"csrf_token": _csrf_token(admin_page.get_data(as_text=True))},
    )
    assert logout.status_code == 302


def test_admin_is_unavailable_without_configured_secret(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _make_client(tmp_path, monkeypatch)
    monkeypatch.setitem(app_module.app.config, "SECRET_KEY", "")
    response = client.get("/admin")
    assert response.status_code == 503
    assert b"SECRET_KEY" in response.data


def test_admin_login_is_rate_limited(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _make_client(tmp_path, monkeypatch)
    login_page = client.get("/admin")
    token = _csrf_token(login_page.get_data(as_text=True))
    for _ in range(5):
        response = client.post(
            "/admin/login",
            data={"csrf_token": token, "username": "dashboard-admin", "password": "wrong"},
        )
        assert response.status_code == 401

    limited = client.post(
        "/admin/login",
        data={"csrf_token": token, "username": "dashboard-admin", "password": "wrong"},
    )
    assert limited.status_code == 429
    assert limited.headers["Retry-After"] == "900"


def test_csv_upload_requires_admin_login(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _make_client(tmp_path, monkeypatch)

    unauthorized = client.post("/api/upload", data={})
    assert unauthorized.status_code == 401
    assert unauthorized.get_json()["message"] == "Authentication required."

    login_page = client.get("/admin?next=upload")
    login_page_text = login_page.get_data(as_text=True)
    assert "Sign in with an admin account to upload a CSV file." in login_page_text
    token = _csrf_token(login_page_text)
    login = client.post(
        "/admin/login",
        data={
            "csrf_token": token,
            "username": "dashboard-admin",
            "password": "a-strong-test-password",
            "next_action": "upload",
        },
    )
    assert login.status_code == 302
    assert login.headers["Location"].endswith("/?upload=1")

    authorized_without_file = client.post("/api/upload", data={})
    assert authorized_without_file.status_code == 400


def test_load_local_env_reads_file_without_overriding_existing_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# Comment line\n"
        "\n"
        "ADMIN_USERNAME='local-admin'\n"
        'export ADMIN_PASSWORD="a-very-strong-local-password"\n'
        "SECRET_KEY=" + ("x" * 64) + "\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("ADMIN_USERNAME", "already-set-admin")
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)

    app_module._load_local_env(env_file)

    assert app_module.os.environ["ADMIN_USERNAME"] == "already-set-admin"
    assert app_module.os.environ["ADMIN_PASSWORD"] == "a-very-strong-local-password"
    assert app_module.os.environ["SECRET_KEY"] == "x" * 64
