"""
Extract metadata and download the configured Kaggle dataset.
Required env vars: KAGGLE_USERNAME, KAGGLE_KEY
Optional: KAGGLE_DATASET_SLUG (default: canggih/jog-description-and-salary-in-indonesia)
"""
import json
import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

KEYWORDS = [
    "Indonesia job", "Indonesia vacancy", "lowongan kerja Indonesia",
    "IT jobs Indonesia", "information technology Indonesia",
    "teknologi informasi Indonesia", "software Indonesia",
    "software engineer Indonesia", "data analyst Indonesia",
    "programmer Indonesia", "IT support Indonesia",
]
DATASET_SLUG = os.getenv(
    "KAGGLE_DATASET_SLUG",
    "canggih/jog-description-and-salary-in-indonesia"
)
OUTPUT_DIR = Path(os.getenv("ETL_RAW_DIR", str(PROJECT_ROOT / "data" / "raw"))) / "kaggle"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def extract():
    if not os.getenv("KAGGLE_USERNAME") or not os.getenv("KAGGLE_KEY"):
        raise RuntimeError("Kredensial Kaggle belum tersedia. Atur KAGGLE_USERNAME dan KAGGLE_KEY.")

    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()

    # Pencarian kata kunci untuk menyimpan daftar dataset relevan sebagai bukti proses pencarian.
    found = {}
    for keyword in KEYWORDS:
        results = api.dataset_list(search=keyword, page=1)
        for item in results:
            ref = getattr(item, "ref", None)
            if ref:
                found[ref] = {
                    "ref": ref,
                    "title": getattr(item, "title", ""),
                    "size": getattr(item, "size", ""),
                    "last_updated": str(getattr(item, "lastUpdated", "")),
                    "matched_keyword": keyword,
                }

    (OUTPUT_DIR / "search_results.json").write_text(
        json.dumps(list(found.values()), ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    # Unduh dataset yang sudah ditetapkan dalam rancangan penelitian,
    # bukan semua hasil pencarian (agar tidak mengunduh dataset acak/berukuran besar).
    api.dataset_download_files(
        DATASET_SLUG,
        path=str(OUTPUT_DIR),
        unzip=True,
        quiet=False
    )

    files = [
        str(p) for p in OUTPUT_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in {".csv", ".json", ".parquet", ".xlsx"}
        and p.name != "search_results.json"
    ]
    if not files:
        raise RuntimeError(f"Tidak ditemukan file data hasil unduhan Kaggle: {DATASET_SLUG}")

    result = {
        "source": "Kaggle",
        "search_keywords": KEYWORDS,
        "search_result_count": len(found),
        "selected_dataset": DATASET_SLUG,
        "downloaded_files": files,
        "downloaded_file_count": len(files),
    }
    (OUTPUT_DIR / "extract_summary.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result

if __name__ == "__main__":
    extract()
