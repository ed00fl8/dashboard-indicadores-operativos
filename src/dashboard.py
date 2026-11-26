#!/usr/bin/env python3
"""Descarga y organiza solicitudes reales de NYC 311 para analizarlas en Power BI."""

import argparse
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
API_URL = "https://data.cityofnewyork.us/resource/erm2-nwe9.json"
SOURCE_URL = "https://data.cityofnewyork.us/311/311-Service-Requests-from-2010-to-Present/erm2-nwe9"
FIELDS = [
    "unique_key", "created_date", "closed_date", "complaint_type",
    "descriptor", "status", "borough", "agency",
]


def get_json(url):
    """Consulta una URL y devuelve la respuesta JSON."""
    request = Request(url, headers={"User-Agent": "StudentDataProject/1.0"})
    with urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def download_data(days=30, page_size=50000):
    """Descarga las solicitudes de los últimos días indicados, por páginas."""
    end = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=days)
    date_filter = (
        f"created_date >= '{start:%Y-%m-%dT%H:%M:%S}' AND "
        f"created_date < '{end:%Y-%m-%dT%H:%M:%S}'"
    )

    records = []
    offset = 0
    while True:
        params = {
            "$select": ",".join(FIELDS),
            "$where": date_filter,
            "$order": "created_date ASC, unique_key ASC",
            "$limit": page_size,
            "$offset": offset,
        }
        url = API_URL + "?" + urlencode(params)
        page = get_json(url)
        if not isinstance(page, list):
            raise ValueError("La API no devolvió una lista de solicitudes.")
        records.extend(page)
        print(f"Registros descargados: {len(records):,}")
        if len(page) < page_size:
            break
        offset += page_size
        time.sleep(0.15)

    metadata = {
        "source": SOURCE_URL,
        "api_url": API_URL,
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "start_date_utc": start.isoformat(),
        "end_date_utc": end.isoformat(),
        "records_downloaded": len(records),
    }
    return records, metadata


def prepare_data(records):
    """Limpia fechas, elimina claves repetidas y agrega columnas sencillas."""
    data = pd.DataFrame(records, columns=FIELDS)
    if data.empty:
        raise ValueError("La fuente no devolvió registros para el periodo solicitado.")

    data["unique_key"] = data["unique_key"].astype("string")
    duplicate_count = int(data["unique_key"].duplicated().sum())
    data = data.drop_duplicates(subset="unique_key").copy()

    data["created_date"] = pd.to_datetime(data["created_date"], errors="coerce", utc=True)
    data["closed_date"] = pd.to_datetime(data["closed_date"], errors="coerce", utc=True)
    missing_created = int(data["created_date"].isna().sum())
    data = data.dropna(subset=["created_date"]).copy()

    data["is_closed"] = data["status"].astype("string").str.strip().str.lower().eq("closed").fillna(False)
    data["has_closed_date"] = data["closed_date"].notna()
    data["status_date_mismatch"] = data["is_closed"] != data["has_closed_date"]

    hours = (data["closed_date"] - data["created_date"]).dt.total_seconds() / 3600
    data["invalid_close_interval"] = hours < 0
    data["resolution_hours"] = hours.where(data["is_closed"] & (hours >= 0))

    age = (pd.Timestamp.now(tz="UTC") - data["created_date"]).dt.total_seconds() / 3600
    data["age_hours"] = age.where(~data["is_closed"])

    stats = {
        "rows_processed": len(data),
        "duplicate_keys": duplicate_count,
        "missing_creation_dates_removed": missing_created,
        "invalid_close_intervals": int(data["invalid_close_interval"].sum()),
        "status_date_mismatches": int(data["status_date_mismatch"].sum()),
    }
    return data, stats


def mark_daily_anomalies(daily):
    """Marca días cuyo volumen es muy superior al de los siete días anteriores."""
    result = daily.copy()
    result["previous_average"] = result["requests_received"].shift(1).rolling(7, min_periods=5).mean()
    result["previous_std"] = result["requests_received"].shift(1).rolling(7, min_periods=5).std(ddof=0)
    result["upper_threshold"] = result["previous_average"] + 3 * result["previous_std"]
    enough_data = result["previous_std"].notna() & (result["previous_std"] > 0)
    result["is_anomaly"] = enough_data & (result["requests_received"] > result["upper_threshold"])
    return result


def make_reports(data):
    """Crea archivos CSV para revisar en Excel o Power BI."""
    PROCESSED.mkdir(parents=True, exist_ok=True)
    data.to_csv(PROCESSED / "requests_clean.csv", index=False, encoding="utf-8-sig")

    daily = data.assign(date=data["created_date"].dt.strftime("%Y-%m-%d"))
    daily = daily.groupby("date", as_index=False).agg(
        requests_received=("unique_key", "nunique"),
        requests_closed=("is_closed", "sum"),
        requests_with_close_date=("has_closed_date", "sum"),
        median_resolution_hours=("resolution_hours", "median"),
    )
    daily.to_csv(PROCESSED / "daily_kpis.csv", index=False, encoding="utf-8-sig")

    by_type = data.assign(complaint_type=data["complaint_type"].fillna("Unspecified"))
    by_type = by_type.groupby("complaint_type", as_index=False).agg(
        requests=("unique_key", "nunique")
    ).sort_values("requests", ascending=False)
    by_type.to_csv(PROCESSED / "by_complaint_type.csv", index=False, encoding="utf-8-sig")

    by_borough = data.assign(borough=data["borough"].fillna("Unspecified"))
    by_borough = by_borough.groupby("borough", as_index=False).agg(
        requests=("unique_key", "nunique")
    ).sort_values("requests", ascending=False)
    by_borough.to_csv(PROCESSED / "by_borough.csv", index=False, encoding="utf-8-sig")

    # Compara cada día con el promedio de los siete días anteriores.
    daily = mark_daily_anomalies(daily)
    daily[["date", "requests_received", "previous_average", "previous_std",
           "upper_threshold", "is_anomaly"]].to_csv(
        PROCESSED / "anomalies.csv", index=False, encoding="utf-8-sig"
    )


def save_metadata(metadata, stats):
    DATA.mkdir(parents=True, exist_ok=True)
    metadata.update(stats)
    metadata["processed_at_utc"] = datetime.now(timezone.utc).isoformat()
    (DATA / "latest_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def process_records(records, metadata):
    data, stats = prepare_data(records)
    make_reports(data)
    save_metadata(metadata, stats)
    print(f"Proceso terminado. Registros organizados: {len(data):,}")
    print(f"Archivos CSV guardados en: {PROCESSED}")


def reprocess_latest():
    """Vuelve a crear los reportes con el último JSON guardado, sin Internet."""
    files = list(RAW.glob("nyc_311_*.json"))
    if not files:
        raise FileNotFoundError("No se encontró una descarga anterior en la carpeta data/raw.")
    raw_file = max(files, key=lambda file: file.stat().st_mtime)
    records = json.loads(raw_file.read_text(encoding="utf-8"))
    metadata_file = DATA / "latest_metadata.json"
    metadata = json.loads(metadata_file.read_text(encoding="utf-8")) if metadata_file.exists() else {}
    metadata["raw_file"] = str(raw_file.relative_to(ROOT))
    process_records(records, metadata)


def main():
    parser = argparse.ArgumentParser(description="Organiza datos públicos de NYC 311.")
    parser.add_argument("--days", type=int, default=30, help="Días que se consultarán (predeterminado: 30).")
    parser.add_argument("--reprocess-latest", action="store_true", help="Usa el último JSON guardado, sin descargar.")
    args = parser.parse_args()

    try:
        if args.reprocess_latest:
            reprocess_latest()
        else:
            records, metadata = download_data(args.days)
            RAW.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            raw_file = RAW / f"nyc_311_{stamp}.json"
            raw_file.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
            metadata["raw_file"] = str(raw_file.relative_to(ROOT))
            process_records(records, metadata)
    except Exception as error:
        print(f"No se pudo completar el proceso: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
