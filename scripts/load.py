"""
Load: memuat hasil transform (staging) ke penyimpanan akhir yang siap dipakai.

Input  : data/processed/jobs_transformed.csv
Output : data/processed/jobs.csv, data/processed/jobs.parquet,
         data/processed/load_summary.json
"""
import json
import os
from datetime import datetime
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

PROCESSED_DIR = Path(
    os.getenv("ETL_PROCESSED_DIR", str(PROJECT_ROOT / "data" / "processed"))
)
INPUT_CSV = PROCESSED_DIR / "jobs_transformed.csv"
OUTPUT_CSV = PROCESSED_DIR / "jobs.csv"
OUTPUT_PARQUET = PROCESSED_DIR / "jobs.parquet"
SUMMARY_JSON = PROCESSED_DIR / "load_summary.json"

REQUIRED_COLUMNS = [
    "source",
    "source_dataset",
    "source_id",
    "job_title",
    "company_name",
    "location",
    "employment_type",
    "experience_level",
    "education_level",
    "job_category",
    "salary_min",
    "salary_max",
    "salary_currency",
    "salary_raw",
    "skills",
    "job_description",
    "posted_date",
    "job_url",
]


def load() -> dict:
    started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    if not INPUT_CSV.exists():
        raise RuntimeError(
            f"File hasil transform tidak ditemukan: {INPUT_CSV}. Jalankan transform terlebih dahulu."
        )

    df = pd.read_csv(INPUT_CSV, low_memory=False)
    missing_columns = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_columns:
        raise RuntimeError(f"Kolom wajib tidak ada pada hasil transform: {missing_columns}")

    # Load ke CSV final.
    df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")

    # Load ke Parquet (jika engine tersedia).
    parquet_written = False
    parquet_error = None
    try:
        df.to_parquet(OUTPUT_PARQUET, index=False)
        parquet_written = True
    except Exception as exc:
        parquet_error = str(exc)

    source_counts = {str(k): int(v) for k, v in df["source"].value_counts().items()}
    summary = {
        "stage": "load",
        "started_at": started_at,
        "finished_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "input": str(INPUT_CSV),
        "rows_loaded": int(len(df)),
        "columns_loaded": list(df.columns),
        "rows_per_source": source_counts,
        "output": {
            "csv": str(OUTPUT_CSV),
            "parquet": str(OUTPUT_PARQUET) if parquet_written else None,
            "parquet_error": parquet_error,
        },
    }
    SUMMARY_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    load()
