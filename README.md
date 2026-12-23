# Bike Sharing Dashboard

A Flask application for analyzing bike-sharing demand using the bundled hourly and daily datasets.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m backend.app
```

Open [http://127.0.0.1:5001](http://127.0.0.1:5001). The app reads its default datasets from `data/` and writes generated charts and reports to `outputs/`.

The dashboard uses the bundled datasets in `data/`. There is no CSV upload or admin account. The dashboard does not collect or store visitor IP addresses or page-view history.

See `data/Readme.txt` for dataset details.
