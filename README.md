# Bike Sharing Dashboard

A Flask application for analyzing bike-sharing demand using the bundled hourly and daily datasets.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m backend.app
```

Open [http://127.0.0.1:5001](http://127.0.0.1:5001). Other devices on the same network can use `http://<server-ip>:5001`. The app reads its default datasets from `data/` and writes generated charts and reports to `output/`.

## Deploy publicly

The repository includes a `render.yaml` configuration for [Render](https://render.com/).

1. Push the repository to GitHub.
2. In Render, select **New > Blueprint** and connect this repository.
3. Render will run `pip install -r requirements.txt` and start the app with Gunicorn.
4. Use the public HTTPS URL Render assigns, for example `https://bike-dashboard.onrender.com`.
5. Set the prompted `ADMIN_USERNAME` and `ADMIN_PASSWORD` values in Render. Use a password with at least 12 characters. Render generates `SECRET_KEY` for session signing.

The dashboard stays public. Admin credentials are used for protected CSV uploads; there is no public registration. The dashboard does not collect or store visitor IP addresses or page-view history. Admin login is rate-limited after five failed attempts from one IP; IP addresses for failed login attempts are stored temporarily in SQLite for this security control.

Locally, copy `.env.example` to `.env` (or export `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and a random `SECRET_KEY` of at least 32 characters before starting the app). `backend/app.py` loads `.env` automatically on startup without overriding shell environment variables; keep `SESSION_COOKIE_SECURE=0` for local HTTP. Generate a key with `python -c "import secrets; print(secrets.token_hex(32))"`. For HTTPS hosting, set `SESSION_COOKIE_SECURE=1`. `PROXY_FIX_X_FOR=1` is configured for Render so login rate limiting uses the client IP supplied by its trusted proxy; only enable proxy fixing when the app is behind the corresponding trusted proxy.

Failed admin login attempts are stored in SQLite at `data/login_attempts.db` by default and are pruned when the rate limit is checked. Keep `debug=True` disabled in hosted environments; the app reads Render's `PORT` environment variable.

See `data/Readme.txt` for dataset details.
