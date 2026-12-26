"""
Runner ETL lokal (tanpa Docker / Airflow).
Menjalankan Extract (Zenodo, Kaggle, Hugging Face) -> Transform -> Load
lalu mengirim notifikasi Telegram.

Contoh pemakaian:
    python run_etl.py
    python run_etl.py --sources zenodo huggingface
    python run_etl.py --skip-extract
    python run_etl.py --no-telegram
"""
import argparse
import os
import sys
import time
import traceback
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

from scripts import extract_huggingface, extract_kaggle, extract_zenodo
from scripts import load as load_stage
from scripts import transform as transform_stage

EXTRACTORS = {
    "zenodo": extract_zenodo.extract,
    "kaggle": extract_kaggle.extract,
    "huggingface": extract_huggingface.extract,
}


def kirim_telegram(pesan: str) -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        print("Token atau Chat ID Telegram belum tersedia.")
        return

    data = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": pesan,
    }).encode()

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        request = urllib.request.Request(url, data=data)
        with urllib.request.urlopen(request, timeout=20) as response:
            print("Notifikasi Telegram berhasil dikirim.")
            print(response.read().decode())
    except Exception as exc:
        print(f"Gagal mengirim notifikasi Telegram: {exc}")


def jalankan_stage(nama: str, fungsi, notifikasi) -> tuple[bool, str | None]:
    """Jalankan satu tahap ETL dengan notifikasi mulai/selesai/gagal."""
    label = nama.upper()
    print(f"\n=== {label} ===")
    notifikasi(
        f"⏳ Mulai {label}\n"
        f"Waktu: {datetime.now():%Y-%m-%d %H:%M:%S}"
    )
    started = time.perf_counter()
    try:
        fungsi()
        duration = time.perf_counter() - started
        print(f"[OK] {nama}")
        notifikasi(
            f"✅ {label} SELESAI\n"
            f"Durasi: {duration:.1f} detik\n"
            f"Waktu: {datetime.now():%Y-%m-%d %H:%M:%S}"
        )
        return True, None
    except Exception as exc:
        duration = time.perf_counter() - started
        print(f"[GAGAL] {nama}: {exc}")
        traceback.print_exc()
        notifikasi(
            f"❌ {label} GAGAL\n"
            f"Durasi: {duration:.1f} detik\n"
            f"Error: {str(exc)[:300]}"
        )
        return False, str(exc)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Jalankan ETL lokal (extract -> transform -> load) tanpa Docker."
    )
    parser.add_argument(
        "--sources",
        nargs="+",
        choices=list(EXTRACTORS.keys()),
        default=list(EXTRACTORS.keys()),
        help="Pilih sumber yang akan dijalankan (default: semua).",
    )
    parser.add_argument(
        "--skip-extract",
        action="store_true",
        help="Lewati tahap extract, langsung jalankan transform & load dari data raw yang ada.",
    )
    parser.add_argument(
        "--no-telegram",
        action="store_true",
        help="Nonaktifkan pengiriman notifikasi Telegram.",
    )
    args = parser.parse_args()

    started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    succeeded = []
    failed = []

    def notifikasi(pesan: str) -> None:
        if not args.no_telegram:
            kirim_telegram(pesan)

    # 1. EXTRACT
    if not args.skip_extract:
        for source in args.sources:
            ok, err = jalankan_stage(f"EXTRACT: {source.upper()}", EXTRACTORS[source], notifikasi)
            if ok:
                succeeded.append(source)
            else:
                failed.append((f"extract:{source}", err or ""))

    # 2. TRANSFORM
    ok_transform, err_transform = jalankan_stage("TRANSFORM", transform_stage.transform, notifikasi)
    if ok_transform:
        succeeded.append("transform")
    else:
        failed.append(("transform", err_transform or ""))

    # 3. LOAD (hanya jika transform berhasil)
    if ok_transform:
        ok_load, err_load = jalankan_stage("LOAD", load_stage.load, notifikasi)
        if ok_load:
            succeeded.append("load")
        else:
            failed.append(("load", err_load or ""))
    else:
        failed.append(("load", "dilewati karena transform gagal"))

    finished_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    summary_lines = [
        "ETL LOKAL SELESAI" if not failed else "ETL LOKAL ADA KEGAGALAN",
        "",
        f"Mulai: {started_at}",
        f"Selesai: {finished_at}",
        f"Berhasil: {', '.join(succeeded) if succeeded else '-'}",
    ]
    if failed:
        summary_lines.append("Gagal:")
        for stage, err in failed:
            summary_lines.append(f"- {stage}: {err[:300]}")

    pesan = "\n".join(summary_lines)
    print("\n" + pesan)

    notifikasi(pesan)

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
