"""
Search Hugging Face dataset repository metadata using the agreed keywords.
Download only the research dataset repositories configured below.
"""
import json
import os
from pathlib import Path
import requests
from dotenv import load_dotenv
from huggingface_hub import snapshot_download

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

API_URL = "https://huggingface.co/api/datasets"
KEYWORDS = [
    "Indonesia job", "Indonesia vacancy", "lowongan kerja Indonesia",
    "IT jobs Indonesia", "information technology Indonesia",
    "teknologi informasi Indonesia", "software Indonesia",
    "software engineer Indonesia", "data analyst Indonesia",
    "programmer Indonesia", "IT support Indonesia",
]
# Dataset yang sudah pernah dipertimbangkan dalam penelitian.
# Tambahkan/hapus repo hanya setelah memastikan dataset tersebut memang digunakan.
TARGET_REPOS = [
    "SandKing/Indonesian-labor-market",
    "alflax77/glints-job-scraping",
]
OUTPUT_DIR = Path(os.getenv("ETL_RAW_DIR", str(PROJECT_ROOT / "data" / "raw"))) / "huggingface"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
HF_TOKEN = os.getenv("HF_TOKEN")  # opsional untuk repo private/gated

def extract():
    headers = {"Authorization": f"Bearer {HF_TOKEN}"} if HF_TOKEN else {}
    found = {}
    for keyword in KEYWORDS:
        response = requests.get(
            API_URL,
            params={"search": keyword, "limit": 100, "full": "true"},
            headers=headers,
            timeout=60
        )
        response.raise_for_status()
        for item in response.json():
            repo_id = item.get("id")
            if repo_id:
                found.setdefault(repo_id, {
                    "id": repo_id,
                    "author": item.get("author"),
                    "downloads": item.get("downloads"),
                    "likes": item.get("likes"),
                    "last_modified": item.get("lastModified"),
                    "matched_keywords": [],
                })
                found[repo_id]["matched_keywords"].append(keyword)

    (OUTPUT_DIR / "search_results.json").write_text(
        json.dumps(list(found.values()), ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    downloaded = []
    failures = []
    for repo_id in TARGET_REPOS:
        # Pastikan repo yang dipilih memang ditemukan atau tetap dapat diakses.
        try:
            local_dir = snapshot_download(
                repo_id=repo_id,
                repo_type="dataset",
                local_dir=str(OUTPUT_DIR / repo_id.replace("/", "__")),
                allow_patterns=[
                    "*.csv", "*.parquet", "*.json", "*.jsonl",
                    "*.xlsx", "*.tsv", "*.zip"
                ],
                token=HF_TOKEN,
            )
            data_files = [
                str(p) for p in Path(local_dir).rglob("*")
                if p.is_file() and p.suffix.lower() in {
                    ".csv", ".parquet", ".json", ".jsonl", ".xlsx", ".tsv", ".zip"
                }
            ]
            if not data_files:
                raise RuntimeError("Repo dapat diakses tetapi tidak ditemukan file data yang didukung.")
            downloaded.extend(data_files)
        except Exception as exc:
            failures.append({"repo_id": repo_id, "error": str(exc)})

    summary = {
        "source": "Hugging Face",
        "search_keywords": KEYWORDS,
        "repositories_found": len(found),
        "selected_repositories": TARGET_REPOS,
        "downloaded_file_count": len(downloaded),
        "downloaded_files": downloaded,
        "download_failures": failures,
    }
    (OUTPUT_DIR / "extract_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if not downloaded:
        raise RuntimeError(f"Tidak ada file berhasil diunduh dari repo Hugging Face: {failures}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary

if __name__ == "__main__":
    extract()
