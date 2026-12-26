"""
Search Zenodo using the agreed keywords, deduplicate by record ID,
and download CSV files from records that meet the relevance threshold.
"""
import json
import os
import re
from html import unescape
from pathlib import Path
import requests
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

API_URL = "https://zenodo.org/api/records"
KEYWORDS = [
    "Indonesia job", "Indonesia vacancy", "lowongan kerja Indonesia",
    "IT jobs Indonesia", "information technology Indonesia",
    "teknologi informasi Indonesia", "software Indonesia",
    "software engineer Indonesia", "data analyst Indonesia",
    "programmer Indonesia", "IT support Indonesia",
]
PAGE_SIZE = int(os.getenv("ZENODO_PAGE_SIZE", "25"))
MAX_PAGES = int(os.getenv("ZENODO_MAX_PAGES", "1"))
MIN_SCORE = int(os.getenv("ZENODO_MIN_SCORE", "3"))
OUTPUT_DIR = Path(os.getenv("ETL_RAW_DIR", str(PROJECT_ROOT / "data" / "raw"))) / "zenodo"
DOWNLOAD_DIR = OUTPUT_DIR / "dataset"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

IT_TERMS = [
    "information technology", "teknologi informasi", "computer science",
    "software", "programmer", "data analyst", "data engineer",
    "data scientist", "IT support", "quality assurance", "network",
    "cybersecurity", "developer", "devops"
]
JOB_TERMS = [
    "job", "jobs", "vacancy", "vacancies", "lowongan kerja",
    "lowongan pekerjaan", "job posting", "job description",
    "recruitment", "employment"
]
COUNTRY_TERMS = ["indonesia", "indonesian"]
HEADERS = {"User-Agent": "Skripsi-ETL-Research/1.0", "Accept": "application/json"}

def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", str(value or ""))
    return re.sub(r"\s+", " ", unescape(value)).lower().strip()

def record_text(record):
    md = record.get("metadata", {})
    creators = " ".join(c.get("name", "") for c in md.get("creators", []))
    keywords = md.get("keywords", [])
    if isinstance(keywords, list):
        keywords = " ".join(map(str, keywords))
    return clean_text(" ".join([
        str(md.get("title", "")), str(md.get("description", "")),
        str(keywords), creators
    ]))

def relevance(record):
    text = record_text(record)
    it_hits = [x for x in IT_TERMS if x in text]
    job_hits = [x for x in JOB_TERMS if x in text]
    country_hits = [x for x in COUNTRY_TERMS if x in text]
    score = (3 if it_hits else 0) + (2 if job_hits else 0) + (2 if country_hits else 0)
    if any(x in text for x in ("dataset", "csv", "job data", "job posting data")):
        score += 1
    return score, it_hits, job_hits, country_hits

def search_keyword(session, keyword):
    results = []
    for page in range(1, MAX_PAGES + 1):
        response = session.get(
            API_URL,
            params={"q": keyword, "size": PAGE_SIZE, "page": page},
            headers=HEADERS,
            timeout=60
        )
        response.raise_for_status()
        payload = response.json()
        hits = payload.get("hits", {}).get("hits", [])
        results.extend(hits)
        if len(hits) < PAGE_SIZE:
            break
    return results

def extract():
    session = requests.Session()
    records = {}
    keyword_matches = {}
    for keyword in KEYWORDS:
        hits = search_keyword(session, keyword)
        for record in hits:
            record_id = str(record.get("id", ""))
            if record_id:
                records[record_id] = record
                keyword_matches.setdefault(record_id, []).append(keyword)

    candidates = []
    for record_id, record in records.items():
        score, it_hits, job_hits, country_hits = relevance(record)
        record["_etl"] = {
            "score": score,
            "matched_keywords": keyword_matches.get(record_id, []),
            "it_matches": it_hits,
            "job_matches": job_hits,
            "country_matches": country_hits,
        }
        if score >= MIN_SCORE:
            candidates.append(record)

    candidates.sort(key=lambda r: r["_etl"]["score"], reverse=True)
    (OUTPUT_DIR / "search_results.json").write_text(
        json.dumps(list(records.values()), ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    (OUTPUT_DIR / "candidates.json").write_text(
        json.dumps(candidates, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    downloaded = []
    errors = []
    for record in candidates:
        for item in record.get("files", []):
            key = item.get("key", "")
            if not key.lower().endswith(".csv"):
                continue
            url = item.get("links", {}).get("self")
            if not url:
                continue
            safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", f'{record.get("id")}_{Path(key).name}')
            target = DOWNLOAD_DIR / safe_name
            try:
                response = session.get(url, headers=HEADERS, timeout=180)
                response.raise_for_status()
                target.write_bytes(response.content)
                downloaded.append(str(target))
            except requests.RequestException as exc:
                errors.append({"record_id": record.get("id"), "file": key, "error": str(exc)})

    summary = {
        "source": "Zenodo",
        "search_keywords": KEYWORDS,
        "unique_records_found": len(records),
        "candidate_records": len(candidates),
        "minimum_relevance_score": MIN_SCORE,
        "downloaded_csv_count": len(downloaded),
        "downloaded_files": downloaded,
        "download_errors": errors,
    }
    (OUTPUT_DIR / "extract_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if not records:
        raise RuntimeError("Zenodo tidak mengembalikan record untuk seluruh kata kunci.")
    if errors and not downloaded:
        raise RuntimeError(f"Semua proses download CSV Zenodo gagal: {errors[:3]}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary

if __name__ == "__main__":
    extract()
