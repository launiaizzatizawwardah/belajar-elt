"""
Runner ETL lokal (tanpa Docker / Airflow).
Menjalankan extract Zenodo, Kaggle, dan Hugging Face lalu mengirim notifikasi Telegram.

Contoh pemakaian:
    python run_etl.py
    python run_etl.py --sources zenodo huggingface
    python run_etl.py --no-telegram
"""
import argparse
import os
import sys
import traceback
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

from scripts import extract_huggingface, extract_kaggle, extract_zenodo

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


def main() -> int:
    parser = argparse.ArgumentParser(description="Jalankan extract dataset tanpa Docker.")
    parser.add_argument(
        "--sources",
        nargs="+",
        choices=list(EXTRACTORS.keys()),
        default=list(EXTRACTORS.keys()),
        help="Pilih sumber yang akan dijalankan (default: semua).",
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

    for source in args.sources:
        print(f"\n=== EXTRACT: {source.upper()} ===")
        try:
            EXTRACTORS[source]()
            succeeded.append(source)
            print(f"[OK] {source}")
        except Exception as exc:
            failed.append((source, str(exc)))
            print(f"[GAGAL] {source}: {exc}")
            traceback.print_exc()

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
        for source, err in failed:
            summary_lines.append(f"- {source}: {err[:300]}")

    pesan = "\n".join(summary_lines)
    print("\n" + pesan)

    if not args.no_telegram:
        kirim_telegram(pesan)

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
