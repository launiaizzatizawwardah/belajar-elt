# belajar-elt

Proyek belajar ETL (Extract, Transform, Load) untuk mengumpulkan dan
menyatukan data lowongan kerja Indonesia dari Kaggle, Zenodo, dan Hugging Face.

## Alur ETL

1. **Extract** (`scripts/extract_*.py`)
   - Kata kunci pencarian diambil dari `scripts/keywords.py` (`IT_KEYWORDS` /
     `SEARCH_KEYWORDS`) yang berfokus pada lowongan IT, dengan konteks
     "Indonesia" (mis. "Data Analyst Indonesia", "DevOps Indonesia",
     "Cyber Security Indonesia").
   - `extract_zenodo.py`: cari record Zenodo berdasarkan kata kunci IT, skor
     relevansi, unduh CSV kandidat ke `data/raw/zenodo/`.
   - `extract_kaggle.py`: cari metadata dataset dan unduh dataset terpilih ke
     `data/raw/kaggle/`.
   - `extract_huggingface.py`: cari metadata dan unduh repo dataset terpilih ke
     `data/raw/huggingface/`.
2. **Transform** (`scripts/transform.py`)
   - **Filter lowongan IT**: hanya baris dengan `job_title`/`job_category`
     yang cocok aturan `is_it_job()` di `scripts/keywords.py` yang diproses;
     lowongan non-IT (sales, HR, keuangan, dsb.) dibuang.
   - Menyatukan atribut ketiga sumber ke skema standar:
     `source, source_dataset, source_id, job_title, company_name, location,
     employment_type, experience_level, education_level, job_category,
     salary_min, salary_max, salary_currency, salary_raw, skills,
     job_description, posted_date, job_url`.
   - Standarisasi kategori (`employment_type`, `experience_level`,
     `education_level`), format tanggal `posted_date` menjadi `YYYY-MM-DD`,
     serta parsing gaji rentang/tunggal menjadi angka.
   - Data cleaning: normalisasi missing value, membuang baris tanpa
     `job_title`, mengisi kolom non-esensial dengan `unknown`, serta
     menghapus duplikasi (duplikat persis, duplikat URL, duplikat isi lintas
     sumber, dan duplikat identitas lowongan bertanggal).
   - Output: `data/processed/jobs_transformed.csv` dan
     `data/processed/transform_summary.json`.
3. **Load** (`scripts/load.py`)
   - Memuat hasil transform ke penyimpanan akhir:
     `data/processed/jobs.csv`, `data/processed/jobs.parquet`, dan
     `data/processed/load_summary.json`.

## Menjalankan

```bash
# Full pipeline lokal (extract -> transform -> load) + notifikasi Telegram
python run_etl.py

# Pilih sumber extract tertentu
python run_etl.py --sources zenodo huggingface

# Lewati extract, langsung transform & load dari data raw yang ada
python run_etl.py --skip-extract

# Tanpa notifikasi Telegram
python run_etl.py --no-telegram
```

Kredensial Telegram dan Kaggle disimpan di `.env` (jangan di-commit).

## Airflow

`dags/belajar.py` dan `docker-compose.yaml` berisi kerangka DAG Airflow
`belajar_etl_pertama` beserta stack Airflow, tetapi task DAG tersebut masih
berupa placeholder (`print`) dan belum memanggil script ETL di atas.
