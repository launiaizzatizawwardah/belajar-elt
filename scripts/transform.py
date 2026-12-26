"""
Transform: menyatukan data dari Kaggle, Zenodo, dan Hugging Face ke dalam
satu skema atribut standar, menstandarkan format tanggal, lalu membersihkan
missing value dan duplikasi.

Input  : data/raw/**  (hasil extract)
Output : data/processed/jobs_transformed.csv + transform_summary.json
"""
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.keywords import IT_KEYWORDS, is_it_job

RAW_DIR = Path(os.getenv("ETL_RAW_DIR", str(PROJECT_ROOT / "data" / "raw")))
PROCESSED_DIR = Path(
    os.getenv("ETL_PROCESSED_DIR", str(PROJECT_ROOT / "data" / "processed"))
)
OUTPUT_CSV = PROCESSED_DIR / "jobs_transformed.csv"
SUMMARY_JSON = PROCESSED_DIR / "transform_summary.json"

# Skema atribut standar untuk seluruh sumber.
UNIFIED_COLUMNS = [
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

# Kolom yang dianggap "wajib" berisi. Jika kosong, baris dibuang.
ESSENTIAL_COLUMNS = ["job_title"]

# Kolom teks/kategorikal yang jika kosong diisi "unknown".
FILL_UNKNOWN_COLUMNS = [
    "company_name",
    "location",
    "employment_type",
    "experience_level",
    "education_level",
    "job_category",
    "skills",
]

# Kolom yang dipakai untuk mendeteksi duplikasi isi (selain metadata sumber).
CONTENT_COLUMNS = [c for c in UNIFIED_COLUMNS if c not in ("source", "source_dataset", "source_id")]

MISSING_TOKENS = {
    "",
    "-",
    "na",
    "n/a",
    "nan",
    "none",
    "null",
    "not specified",
    "not specified.",
    "tidak ditemukan",
    "tidak ada",
    "tidak disediakan",
    "unknown",
    "perusahaan tidak menampilkan gaji",
}


# ---------------------------------------------------------------------------
# Helper pembersihan nilai
# ---------------------------------------------------------------------------

def _is_missing(value) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and np.isnan(value):
        return True
    return False


def clean_text(value):
    if _is_missing(value):
        return np.nan
    text = str(value).replace("\u00a0", " ").strip()
    text = re.sub(r"\s+", " ", text)
    if text.lower() in MISSING_TOKENS:
        return np.nan
    return text


def clean_text_series(series: pd.Series) -> pd.Series:
    return series.map(clean_text).astype("object")


# ---------------------------------------------------------------------------
# Standarisasi kategori
# ---------------------------------------------------------------------------

EMPLOYMENT_PATTERNS = [
    ("full_time", [r"\bfull[\s_-]*time\b", r"\bpenuh waktu\b"]),
    ("part_time", [r"\bpart[\s_-]*time\b", r"\bparuh waktu\b"]),
    ("internship", [r"\binternship\b", r"\bmagang\b"]),
    ("contract", [r"\bcontract\b", r"\bkontrak\b"]),
    ("temporary", [r"\btemporary\b", r"\btemporer\b"]),
    ("project_based", [r"\bproject[\s_-]*based\b", r"\bberbasis proyek\b"]),
    ("freelance", [r"\bfreelance\b"]),
    ("permanent", [r"\bpermanent\b", r"\btetap\b"]),
    ("casual", [r"\bcasual\b", r"\bkasual\b"]),
]


def normalize_employment_type(value):
    if _is_missing(value):
        return np.nan
    text = str(value).lower()
    parts = re.split(r"[,;/|\n]+", text)
    found = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        matched = False
        for canonical, patterns in EMPLOYMENT_PATTERNS:
            if any(re.search(p, part) for p in patterns):
                if canonical not in found:
                    found.append(canonical)
                matched = True
        if not matched:
            # Coba deteksi langsung dari token yang tidak terpisah.
            for canonical, patterns in EMPLOYMENT_PATTERNS:
                if any(re.search(p, part) for p in patterns):
                    if canonical not in found:
                        found.append(canonical)
    if not found:
        for canonical, patterns in EMPLOYMENT_PATTERNS:
            if any(re.search(p, text) for p in patterns):
                found.append(canonical)
    return "; ".join(found) if found else np.nan


EDUCATION_ORDER = [
    ("doctorate", [r"\bdoctorate\b", r"\bdoktor\b", r"\bs3\b", r"\bphd\b"]),
    ("master", [r"\bmaster\b", r"\bmagister\b", r"\bs2\b"]),
    ("bachelor", [r"\bbachelor\b", r"\bsarjana\b", r"\bs1\b"]),
    ("diploma", [r"\bdiploma\b", r"\bd[1-4]\b"]),
    ("high_school", [r"\bhigh[\s_-]*school\b", r"\bsecondary[\s_-]*school\b", r"\bsma\b", r"\bsmk\b", r"\bsmu\b", r"\bstm\b"]),
    ("primary_school", [r"\bprimary[\s_-]*school\b", r"\bsd\b"]),
    ("professional", [r"\bprofessional\b", r"\bsertifikat professional\b"]),
]


def normalize_education_level(value):
    if _is_missing(value):
        return np.nan
    text = str(value).lower()
    for canonical, patterns in EDUCATION_ORDER:
        if any(re.search(p, text) for p in patterns):
            return canonical
    return np.nan


def normalize_experience_level(value):
    if _is_missing(value):
        return np.nan
    text = str(value).lower().strip()
    if text in {"junior", "mid", "senior"}:
        return text
    # Cari rentang "1 - 3 tahun" / "0-1 years" atau angka tunggal "5 tahun".
    numbers = [float(x) for x in re.findall(r"\d+(?:[.,]\d+)?", text.replace(",", "."))]
    if numbers:
        max_year = max(numbers)
        if max_year <= 1:
            return "entry"
        if max_year <= 3:
            return "junior"
        if max_year <= 5:
            return "mid"
        return "senior"
    if "senior" in text:
        return "senior"
    if "junior" in text or "entry" in text:
        return "junior"
    if "mid" in text:
        return "mid"
    return np.nan


# ---------------------------------------------------------------------------
# Standarisasi tanggal & gaji
# ---------------------------------------------------------------------------

def standardize_date(series: pd.Series) -> pd.Series:
    cleaned = clean_text_series(series)
    try:
        parsed = pd.to_datetime(cleaned, errors="coerce", utc=True, format="mixed")
    except TypeError:
        # Pandas versi lama belum mendukung format="mixed": parse per nilai unik.
        unique_values = cleaned.dropna().unique()
        lookup = {v: pd.to_datetime(v, errors="coerce", utc=True) for v in unique_values}
        parsed = cleaned.map(lookup)
    return parsed.dt.strftime("%Y-%m-%d")


def _parse_number_token(token: str) -> float:
    token = token.strip()
    # Format Indonesia: 7.000.000 atau 7.000.000,50
    if re.match(r"^\d{1,3}(\.\d{3})+(,\d+)?$", token):
        token = token.replace(".", "").replace(",", ".")
    elif re.match(r"^\d{1,3}(,\d{3})+(\.\d+)?$", token):
        token = token.replace(",", "")
    else:
        token = token.replace(",", ".")
    return float(token)


def parse_salary(raw, currency=None):
    """Mengembalikan (salary_min, salary_max, salary_currency)."""
    if _is_missing(raw):
        return np.nan, np.nan, np.nan

    cur = clean_text(currency) if not _is_missing(currency) else np.nan

    if isinstance(raw, (int, float, np.integer, np.floating)):
        if pd.isna(raw):
            return np.nan, np.nan, cur
        value = float(raw)
        return value, value, cur

    text = str(raw)
    upper = text.upper()
    if _is_missing(cur):
        if "USD" in upper or "$" in text:
            cur = "USD"
        elif "IDR" in upper or "RP" in upper:
            cur = "IDR"

    tokens = re.findall(r"\d+(?:[.,]\d+)*", text)
    numbers = []
    for token in tokens:
        try:
            numbers.append(_parse_number_token(token))
        except ValueError:
            continue
    if not numbers:
        return np.nan, np.nan, cur
    if len(numbers) == 1:
        return numbers[0], numbers[0], cur
    return min(numbers[:2]), max(numbers[:2]), cur


def standardize_salary(df: pd.DataFrame) -> pd.DataFrame:
    parsed = df.apply(
        lambda row: parse_salary(row.get("salary_raw"), row.get("salary_currency")),
        axis=1,
        result_type="expand",
    )
    parsed.columns = ["salary_min", "salary_max", "salary_currency"]
    df["salary_min"] = parsed["salary_min"].astype(float)
    df["salary_max"] = parsed["salary_max"].astype(float)
    df["salary_currency"] = parsed["salary_currency"]
    return df


def standardize_skills(value):
    """Mengubah list python-string / teks dipisah koma menjadi 'a; b; c'."""
    if _is_missing(value):
        return np.nan
    text = str(value).strip()
    if not text:
        return np.nan
    items = []
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1]
        items = [part.strip().strip("'\"") for part in inner.split(",")]
    else:
        items = [part.strip() for part in re.split(r"[,;\n]+", text)]
    cleaned = []
    for item in items:
        item = item.strip().strip("'\"")
        if item and item.lower() not in {"nan", "none", "null"} and item not in cleaned:
            cleaned.append(item)
    return "; ".join(cleaned) if cleaned else np.nan


def _last_line(value):
    if _is_missing(value):
        return np.nan
    lines = [ln.strip() for ln in str(value).splitlines() if ln.strip()]
    return lines[-1] if lines else np.nan


def _extract_years_text(value):
    """Ambil frasa '1 - 3 tahun pengalaman' dari teks Experience Glints."""
    if _is_missing(value):
        return np.nan
    match = re.search(r"(\d+\s*(?:-\s*\d+)?\s*tahun(?:\s+pengalaman)?)", str(value))
    return match.group(1) if match else np.nan


# ---------------------------------------------------------------------------
# Mapping tiap skema sumber ke atribut standar
# ---------------------------------------------------------------------------

def map_kaggle_like(df: pd.DataFrame, source: str, dataset: str) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["source"] = source
    out["source_dataset"] = dataset
    out["source_id"] = df.get("id")
    out["job_title"] = df.get("job_title")
    out["company_name"] = np.nan
    out["location"] = df.get("location")
    out["employment_type"] = df.get("employment_type")
    out["experience_level"] = df.get("experience_level")
    out["education_level"] = df.get("education_level")
    out["job_category"] = df.get("job_function")
    out["salary_raw"] = df.get("salary")
    out["salary_currency"] = df.get("salary_currency")
    out["skills"] = np.nan
    out["job_description"] = df.get("job_description")
    out["posted_date"] = np.nan
    out["job_url"] = np.nan
    return out


def map_hf_glints(df: pd.DataFrame, dataset: str) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["source"] = "huggingface"
    out["source_dataset"] = dataset
    out["source_id"] = np.nan
    out["job_title"] = df.get("job_title")
    out["company_name"] = df.get("company_name")
    out["location"] = df.get("location")
    out["employment_type"] = df.get("job_type")
    out["experience_level"] = df.get("experience_level")
    out["education_level"] = df.get("education_req")
    out["job_category"] = df.get("category_scraped")
    out["salary_raw"] = df.get("salary_range")
    out["salary_currency"] = np.nan
    out["skills"] = df.get("job_requirements")
    out["job_description"] = df.get("job_responsibilities")
    out["posted_date"] = df.get("posted_date")
    out["job_url"] = np.nan
    return out


def map_zenodo_glints(df: pd.DataFrame, dataset: str) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["source"] = "zenodo"
    out["source_dataset"] = dataset
    out["source_id"] = np.nan
    out["job_title"] = df.get("title")
    out["company_name"] = df.get("company")
    out["location"] = df.get("Location")
    out["employment_type"] = df.get("Work Type").map(_last_line)
    out["experience_level"] = df.get("Experience").map(_extract_years_text)
    out["education_level"] = df.get("Education")
    out["job_category"] = np.nan
    out["salary_raw"] = df.get("Salary")
    out["salary_currency"] = np.nan
    out["skills"] = df.get("skills")
    out["job_description"] = np.nan
    out["posted_date"] = np.nan
    out["job_url"] = df.get("link")
    return out


def map_zenodo_jobstreet(df: pd.DataFrame, dataset: str) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["source"] = "zenodo"
    out["source_dataset"] = dataset
    out["source_id"] = np.nan
    out["job_title"] = df.get("Job Title")
    out["company_name"] = df.get("Company Name")
    out["location"] = df.get("Location")
    out["employment_type"] = df.get("Job Type")
    out["experience_level"] = np.nan
    out["education_level"] = np.nan
    out["job_category"] = np.nan
    out["salary_raw"] = df.get("Salary")
    out["salary_currency"] = np.nan
    out["skills"] = np.nan
    out["job_description"] = df.get("Job Description")
    out["posted_date"] = np.nan
    out["job_url"] = df.get("Link")
    return out


def map_zenodo_jobpostings(df: pd.DataFrame, dataset: str) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["source"] = "zenodo"
    out["source_dataset"] = dataset
    out["source_id"] = df.get("posting_id")
    out["job_title"] = df.get("job_title")
    out["company_name"] = df.get("company")
    out["location"] = df.get("location")
    out["employment_type"] = df.get("work_type")
    out["experience_level"] = df.get("experience_level")
    out["education_level"] = np.nan
    out["job_category"] = df.get("job_role")
    out["salary_raw"] = np.nan
    out["salary_currency"] = np.nan
    out["skills"] = df.get("extracted_skills")
    out["job_description"] = np.nan
    out["posted_date"] = df.get("posted_date")
    out["job_url"] = df.get("job_url")
    return out


# ---------------------------------------------------------------------------
# Pembacaan file raw
# ---------------------------------------------------------------------------

def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def read_raw_csv(path: Path) -> pd.DataFrame:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        header = fh.readline()
    sep = "|" if header.count("|") > header.count(",") else ","
    return pd.read_csv(path, sep=sep, low_memory=False, encoding="utf-8", encoding_errors="replace")


def collect_frames():
    frames = []
    loaded_files = []
    skipped_files = []

    # --- Kaggle: pakai all.csv jika ada (gabungan train+test), else train+test ---
    kaggle_dir = RAW_DIR / "kaggle"
    kaggle_all = kaggle_dir / "all.csv"
    if kaggle_all.exists():
        df = read_raw_csv(kaggle_all)
        frames.append(map_kaggle_like(df, "kaggle", _rel(kaggle_all)))
        loaded_files.append(_rel(kaggle_all))
    else:
        for name in ("train.csv", "test.csv"):
            path = kaggle_dir / name
            if path.exists():
                df = read_raw_csv(path)
                frames.append(map_kaggle_like(df, "kaggle", _rel(path)))
                loaded_files.append(_rel(path))

    # --- Hugging Face ---
    hf_dir = RAW_DIR / "huggingface"
    sandking_dir = hf_dir / "SandKing__Indonesian-labor-market"
    for name, reader in (
        ("indonesian_jobs.parquet", pd.read_parquet),
        ("final_data.csv", read_raw_csv),
    ):
        path = sandking_dir / name
        if path.exists():
            try:
                df = reader(path)
                frames.append(map_kaggle_like(df, "huggingface", _rel(path)))
                loaded_files.append(_rel(path))
            except Exception as exc:
                skipped_files.append({"file": _rel(path), "reason": f"gagal dibaca: {exc}"})

    glints_hf = hf_dir / "alflax77__glints-job-scraping" / "glints_dataset.csv"
    if glints_hf.exists():
        try:
            df = read_raw_csv(glints_hf)
            frames.append(map_hf_glints(df, _rel(glints_hf)))
            loaded_files.append(_rel(glints_hf))
        except Exception as exc:
            skipped_files.append({"file": _rel(glints_hf), "reason": f"gagal dibaca: {exc}"})

    # --- Zenodo: hanya file yang skemanya dikenali ---
    zenodo_dir = RAW_DIR / "zenodo" / "dataset"
    if zenodo_dir.exists():
        for path in sorted(zenodo_dir.glob("*.csv")):
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as fh:
                    header = fh.readline()
                sep = "|" if header.count("|") > header.count(",") else ","
                cols = [c.strip() for c in header.strip().split(sep)]
                colset = set(cols)
                if {"posting_id", "job_title", "posted_date"} <= colset:
                    df = pd.read_csv(path, low_memory=False, encoding="utf-8", encoding_errors="replace")
                    frames.append(map_zenodo_jobpostings(df, _rel(path)))
                elif {"title", "link", "skills"} <= colset:
                    df = pd.read_csv(path, low_memory=False, encoding="utf-8", encoding_errors="replace")
                    frames.append(map_zenodo_glints(df, _rel(path)))
                elif {"Job Title", "Link", "Job Description"} <= colset:
                    df = pd.read_csv(path, low_memory=False, encoding="utf-8", encoding_errors="replace")
                    frames.append(map_zenodo_jobstreet(df, _rel(path)))
                else:
                    skipped_files.append({
                        "file": _rel(path),
                        "reason": "skema tidak dikenali sebagai data lowongan kerja",
                    })
                    continue
                loaded_files.append(_rel(path))
            except Exception as exc:
                skipped_files.append({"file": _rel(path), "reason": f"gagal dibaca: {exc}"})

    return frames, loaded_files, skipped_files


# ---------------------------------------------------------------------------
# Transform utama
# ---------------------------------------------------------------------------

def transform() -> dict:
    started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    frames, loaded_files, skipped_files = collect_frames()
    if not frames:
        raise RuntimeError(
            "Tidak ada data raw yang bisa ditransformasi. Jalankan extract terlebih dahulu."
        )

    df = pd.concat(frames, ignore_index=True)
    raw_rows = len(df)

    # Pastikan semua kolom standar tersedia.
    for col in UNIFIED_COLUMNS:
        if col not in df.columns:
            df[col] = np.nan
    df = df[UNIFIED_COLUMNS]

    # 1. Standarisasi teks & format tanggal.
    for col in [
        "job_title", "company_name", "location", "job_category",
        "salary_raw", "skills", "job_description", "job_url",
    ]:
        if col == "skills":
            df[col] = df[col].map(standardize_skills)
        else:
            df[col] = clean_text_series(df[col])

    df["source"] = clean_text_series(df["source"])
    df["source_dataset"] = clean_text_series(df["source_dataset"])
    df["source_id"] = clean_text_series(df["source_id"])
    df["posted_date"] = standardize_date(df["posted_date"])

    # 1b. Filter hanya lowongan IT (berdasarkan job_title dan job_category).
    rows_per_source_before_filter = {
        str(k): int(v) for k, v in df["source"].value_counts().items()
    }
    it_mask = pd.Series(
        [
            is_it_job("" if pd.isna(title) else title, "" if pd.isna(cat) else cat)
            for title, cat in zip(df["job_title"], df["job_category"])
        ],
        index=df.index,
    )
    rows_before_it_filter = int(len(df))
    df = df[it_mask].copy()
    rows_after_it_filter = int(len(df))
    filtered_non_it_rows = rows_before_it_filter - rows_after_it_filter
    rows_per_source_after_filter = {
        str(k): int(v) for k, v in df["source"].value_counts().items()
    }

    # 2. Standarisasi atribut kategorikal.
    df["employment_type"] = df["employment_type"].map(normalize_employment_type)
    df["education_level"] = df["education_level"].map(normalize_education_level)
    df["experience_level"] = df["experience_level"].map(normalize_experience_level)

    # 3. Standarisasi gaji (min, max, mata uang).
    df = standardize_salary(df)

    missing_before = {
        col: int(df[col].isna().sum()) for col in UNIFIED_COLUMNS
    }

    # 4. Missing value: buang baris tanpa job_title, isi kolom non-esensial "unknown".
    missing_title_mask = df["job_title"].isna()
    dropped_missing_title = int(missing_title_mask.sum())
    df = df[~missing_title_mask].copy()

    filled_unknown = {}
    for col in FILL_UNKNOWN_COLUMNS:
        count_na = int(df[col].isna().sum())
        filled_unknown[col] = count_na
        df[col] = df[col].fillna("unknown")

    # 5. Duplikasi.
    rows_after_missing = len(df)

    # 5a. Duplikat persis (seluruh atribut standar).
    before = len(df)
    df = df.drop_duplicates()
    dropped_exact_duplicates = before - len(df)

    # 5b. Duplikat berdasarkan URL lowongan (jika URL tersedia).
    has_url = df["job_url"].notna() & (df["job_url"].astype(str).str.len() > 0)
    before = len(df)
    df = df[~(has_url & df.duplicated(subset=["job_url"], keep="first"))]
    dropped_duplicate_urls = before - len(df)

    # 5c. Duplikat isi lowongan lintas sumber (abaikan metadata sumber).
    before = len(df)
    df = df.drop_duplicates(subset=CONTENT_COLUMNS, keep="first")
    dropped_duplicate_content = before - len(df)

    # 5d. Duplikat identitas lowongan (judul + perusahaan + lokasi + tanggal)
    # untuk baris yang memiliki tanggal. Baris tanpa tanggal tidak digabung
    # dengan aturan ini agar lowongan berbeda tidak ikut terbuang.
    business_key = ["job_title", "company_name", "location", "posted_date"]
    before = len(df)
    has_date = df["posted_date"].notna()
    dated = df[has_date].drop_duplicates(subset=business_key, keep="first")
    undated = df[~has_date]
    df = pd.concat([dated, undated], ignore_index=True)
    dropped_duplicate_business_key = before - len(df)

    df = df.reset_index(drop=True)

    # Urutkan kolom agar konsisten.
    df = df[UNIFIED_COLUMNS]

    # Simpan hasil staging.
    df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")

    source_counts = {str(k): int(v) for k, v in df["source"].value_counts().items()}
    summary = {
        "stage": "transform",
        "started_at": started_at,
        "finished_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "loaded_files": loaded_files,
        "skipped_files": skipped_files,
        "unified_columns": UNIFIED_COLUMNS,
        "raw_rows": int(raw_rows),
        "rows_after_transform": int(len(df)),
        "rows_before_dedup": int(rows_after_missing),
        "it_filter": {
            "keywords": IT_KEYWORDS,
            "fields": ["job_title", "job_category"],
            "rows_before_filter": rows_before_it_filter,
            "filtered_non_it_rows": int(filtered_non_it_rows),
            "rows_after_filter": rows_after_it_filter,
            "rows_per_source_before_filter": rows_per_source_before_filter,
            "rows_per_source_after_filter": rows_per_source_after_filter,
        },
        "cleaning": {
            "missing_value": {
                "missing_before_per_column": missing_before,
                "dropped_rows_missing_job_title": dropped_missing_title,
                "filled_with_unknown": filled_unknown,
            },
            "duplicates": {
                "dropped_exact_duplicates": dropped_exact_duplicates,
                "dropped_duplicate_urls": dropped_duplicate_urls,
                "dropped_duplicate_content": dropped_duplicate_content,
                "dropped_duplicate_business_key": dropped_duplicate_business_key,
                "total_dropped_duplicates": (
                    dropped_exact_duplicates
                    + dropped_duplicate_urls
                    + dropped_duplicate_content
                    + dropped_duplicate_business_key
                ),
            },
        },
        "output": {
            "csv": str(OUTPUT_CSV),
            "rows": int(len(df)),
            "rows_per_source": source_counts,
        },
    }
    SUMMARY_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    transform()
