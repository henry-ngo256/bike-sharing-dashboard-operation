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

Keep `debug=True` disabled in hosted environments. The app automatically reads Render's `PORT` environment variable.

See `data/Readme.txt` for dataset details.
