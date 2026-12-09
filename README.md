# Bike Sharing Dashboard

A Flask application for analyzing bike-sharing demand using the bundled hourly and daily datasets.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m backend.app
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). The app reads its default datasets from `data/` and writes generated charts and reports to `output/`.

See `data/Readme.txt` for dataset details.
