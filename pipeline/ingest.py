"""Download the earthquake catalogue from the USGS into one CSV file."""

import csv
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

API_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
RAW_CSV = Path(__file__).parent.parent / "data" / "raw" / "earthquakes.csv"
FIRST_YEAR = 1960
YEARS_PER_REQUEST = 10
MIN_EXPECTED_ROWS = 10_000

# Rectangle around Peru. It also covers parts of the neighbouring countries.
SEARCH = {
    "format": "csv",
    "minlatitude": -20,
    "maxlatitude": 1,
    "minlongitude": -84,
    "maxlongitude": -68,
    "minmagnitude": 4,
    "orderby": "time-asc",
}


def build_url(start_year, end_year):
    dates = {"starttime": f"{start_year}-01-01", "endtime": f"{end_year}-01-01"}
    return f"{API_URL}?{urlencode(SEARCH | dates)}"


def download(url, timeout=120):
    with urlopen(url, timeout=timeout) as response:
        text = response.read().decode("utf-8")
    return list(csv.DictReader(text.splitlines()))


def download_all():
    rows = []
    last_year = datetime.now(timezone.utc).year
    for start in range(FIRST_YEAR, last_year + 1, YEARS_PER_REQUEST):
        chunk = download(build_url(start, start + YEARS_PER_REQUEST))
        print(f"{start}-{start + YEARS_PER_REQUEST - 1}: {len(chunk):>6,} earthquakes")
        rows.extend(chunk)
    return rows


def save(rows, path=RAW_CSV):
    if len(rows) < MIN_EXPECTED_ROWS:
        raise ValueError(f"Only {len(rows)} rows downloaded; keeping the previous file.")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    with temp.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temp, path)


if __name__ == "__main__":
    rows = download_all()
    save(rows)
    print(f"Saved {len(rows):,} rows to {RAW_CSV}")
