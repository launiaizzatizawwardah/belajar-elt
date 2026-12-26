import os
import urllib.request
import urllib.parse

import pendulum
from airflow.sdk import dag, task


# ==========================================
# FUNGSI KIRIM PESAN TELEGRAM
# ==========================================

def kirim_telegram(pesan):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        print("Token atau Chat ID Telegram belum tersedia.")
        return

    data = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": pesan
    }).encode()

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    try:
        request = urllib.request.Request(url, data=data)
        response = urllib.request.urlopen(request, timeout=20)
        print("Notifikasi Telegram berhasil dikirim.")
        print(response.read().decode())

    except Exception as e:
        print(f"Gagal mengirim notifikasi Telegram: {e}")


# ==========================================
# NOTIFIKASI JIKA ETL GAGAL
# ==========================================

def telegram_notifikasi_gagal(context):
    ti = context.get("ti")

    dag_id = ti.dag_id
    task_id = ti.task_id
    tanggal = str(context.get("logical_date", "-"))
    error = str(context.get("exception", "Tidak diketahui"))

    pesan = (
        "🚨 ETL GAGAL!\n\n"
        f"DAG: {dag_id}\n"
        f"Task: {task_id}\n"
        f"Waktu: {tanggal}\n"
        f"Error: {error[:500]}\n\n"
        "Silakan periksa log Airflow."
    )

    kirim_telegram(pesan)


# ==========================================
# DAG ETL
# ==========================================

@dag(
    dag_id="belajar_etl_pertama",
    schedule=None,
    start_date=pendulum.datetime(2026, 12, 26, tz="Asia/Jakarta"),
    catchup=False,
    tags=["belajar", "etl", "telegram"],
)

def belajar_etl_pertama():

    @task(on_failure_callback=telegram_notifikasi_gagal)
    def extract():
        print("EXTRACT: Mengambil data lowongan pekerjaan.")

    @task(on_failure_callback=telegram_notifikasi_gagal)
    def transform():
        print("TRANSFORM: Membersihkan dan menstandarkan data.")

    @task(on_failure_callback=telegram_notifikasi_gagal)
    def load():
        print("LOAD: Menyimpan hasil ETL ke CSV.")

    @task
    def notifikasi_sukses():
        pesan = (
            "✅ ETL BERHASIL!\n\n"
            "DAG: belajar_etl_pertama\n"
            "Status: Success\n"
            "Seluruh proses Extract, Transform, dan Load "
            "berhasil dijalankan.\n\n"
            "Monitoring Airflow selesai."
        )

        kirim_telegram(pesan)

    hasil_extract = extract()
    hasil_transform = transform()
    hasil_load = load()

    notifikasi = notifikasi_sukses()

    hasil_extract >> hasil_transform >> hasil_load >> notifikasi


belajar_etl_pertama()