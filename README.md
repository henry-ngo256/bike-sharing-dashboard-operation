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

The dashboard stays public. Visit `/admin` and sign in with those admin credentials to view aggregated visitor IPs, visit counts, and first/last visit times, or clear the log. There is no public registration. Login is temporarily rate-limited after five failed attempts from one IP. The app records the IP and UTC timestamp only when the dashboard home page is opened; it does not store the full request URL. Visitors are informed of this on the dashboard.

Locally, copy `.env.example` to `.env` (or export `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and a random `SECRET_KEY` of at least 32 characters before starting the app). `backend/app.py` loads `.env` automatically on startup without overriding shell environment variables; keep `SESSION_COOKIE_SECURE=0` for local HTTP. Generate a key with `python -c "import secrets; print(secrets.token_hex(32))"`. For HTTPS hosting, set `SESSION_COOKIE_SECURE=1`. `PROXY_FIX_X_FOR=1` is configured for Render so logged IPs come from its trusted proxy header; only enable proxy fixing when the app is behind the corresponding trusted proxy.

Visitor logs are stored in SQLite at `data/access_log.db` by default and remain until cleared by an admin. Render's default filesystem is ephemeral, so logs can be lost when the service restarts or redeploys. Use a persistent disk/database and set `ACCESS_LOG_DB_PATH` if logs must survive deployments. Keep `debug=True` disabled in hosted environments; the app reads Render's `PORT` environment variable.

See `data/Readme.txt` for dataset details.
