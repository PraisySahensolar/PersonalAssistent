# services/gemini_service.py
import os
import PIL.Image
from google import genai
from google.genai import types
from dotenv import load_dotenv

# Hubungkan ke client database tunggal dan prompt aturan resmi
from services.db_service import supabase
from rules import KAPRODI_SYSTEM_PROMPT

load_dotenv()
client = genai.Client()

# Tempat penyimpanan cache kurikulum prodi di RAM
KURIKULUM_CACHE = {}

def remove_markdown_bold(text):
    """Menghapus paksa tanda bintang ganda (**) dari teks respon Gemini"""
    return text.replace("**", "")

def ambil_data_kurikulum(prodi_name):
    """Menarik data sebaran kurikulum dari database Supabase dan memuatnya ke dalam cache global RAM"""
    prodi_map = {"informatika": 1, "sistem informasi": 2, "teknologi informasi": 3}
    nama_bersih = prodi_name.lower().replace("user prodi:", "").strip()
    prodi_id = prodi_map.get(nama_bersih, 1)
    
    if prodi_id in KURIKULUM_CACHE:
        return KURIKULUM_CACHE[prodi_id]
        
    print(f"🔍 [DB FETCH]: Menarik rincian Kurikulum Supabase untuk rumpun Prodi ID: {prodi_id}")
    try:
        response = supabase.table("kurikulum").select("*").eq("prodi_id", prodi_id).execute()
        data = response.data
        if len(data) == 0: 
            return "DATABASE SEBARAN KURIKULUM KOSONG"

        teks_kurikulum = "DAFTAR KURIKULUM RESMI (DATABASE):\n"
        for m in data:
            teks_kurikulum += f"- [{m['kode_matkul']}] {m['nama_matkul']} | {m['sks']} SKS | Prasyarat: {m['prasyarat']}\n"
        
        KURIKULUM_CACHE[prodi_id] = teks_kurikulum
        return teks_kurikulum
    except Exception as e:
        print(f"❌ [DB FETCH CRASH]: Gagal memuat data sebaran kurikulum: {e}")
        return f"Gagal mengekstrak kurikulum dari database: {e}"

def pangkas_riwayat(history_string, max_turns=6):
    """Membatasi rentang baris riwayat obrolan agar tidak memakan batas limit token chat bebas"""
    lines = history_string.strip().split("\n")
    max_lines = max_turns * 2
    if len(lines) > max_lines:
        return "\n".join(lines[-max_lines:])
    return history_string

def get_ai_response(pertanyaan_user, prodi_name, history="", semester_aktif=None, nama_mahasiswa=None, matkul_lulus_db="", ipk_g=0.0, ipk_m=0.0):
    """Mengirimkan instruksi teks mahasiswa ke model Gemini 2.5 Flash dengan sistem sensor anti-duplikasi"""
    kurikulum = ambil_data_kurikulum(prodi_name)
    history_pangkas = pangkas_riwayat(history)
    
    info_tambahan = "Konteks Active Rencana Rencana Studi Mahasiswa Saat Ini:\n"
    if nama_mahasiswa: info_tambahan += f"- Nama Lengkap: {nama_mahasiswa}\n"
    info_tambahan += f"- Program Studi: {prodi_name}"
    if semester_aktif: info_tambahan += f"\n- Berada di Semester Rencana Baru: {semester_aktif}"

    prompt = (
        f"{kurikulum}\n\n"
        f"DATA SELURUH MATA KULIAH YANG TERCATAT SUDAH LULUS (DATABASE PERSISTENCE):\n{matkul_lulus_db}\n\n"
        f"STATUS AKADEMIK MAHASISWA SAAT INI:\n{info_tambahan}\n"
        f"- IPK Kumulatif (General) Saat Ini: {ipk_g}\n"
        f"- IPK Spesialisasi (Major) Saat Ini: {ipk_m}\n\n"
        f"RIWAYAT PERCAKAPAN SEBELUMNYA (DIPANGKAS):\n{history_pangkas}\n\n"
        f"PERTANYAAN/PERINTAH MAHASISWA: {pertanyaan_user}\n\n"
        "PENTING:\n"
        "1. Jawab secara ringkas, jelas, dan gunakan DATA KURIKULUM RESMI di atas.\n"
        "2. DILARANG menggunakan tanda bintang (**) untuk menebalkan tulisan.\n"
        "3. KROSCEK ANTI-REKOMENDASI GANDA: Keluarkan matkul yang SUDAH PERNAH DIAMBIL/LULUS.\n"
        "4. LOGIKA AMBIL MATKUL ATAS: Jika semester berjalan lulus semua dan SKS SISA, ambil matkul dari SEMESTER DI ATASNYA."
    )
    
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash', contents=prompt,
            config=types.GenerateContentConfig(system_instruction=KAPRODI_SYSTEM_PROMPT)
        )
        return remove_markdown_bold(response.text)
    except Exception as e:
        err_msg = str(e).lower()
        if any(keyword in err_msg for keyword in ["429", "503", "quota", "unavailable", "demand"]):
            print("⚠️ [SYSTEM WARNING]: Server Google Gemini sibuk atau memicu pembatasan limit (429/503).")
            return "⚠️ SERVER SEDANG SIBUK.\n━━━━━━━━━━━━━━━━━━━━━━━━\nLayanan Pemindayan Sedang mengalami lonjakan permintaan yang sangat tinggi di server pusat.\n\nMohon tunggu sekitar 1 menit lalu coba kirimkan pesan Anda kembali ya! ⏳"
        raise e

def get_ai_response_from_image(image_path, prodi_name):
    """Membaca file gambar dokumen KRS/Nilai menggunakan pengkondisian OCR Cross-Referencing Lintas Kolom"""
    img = PIL.Image.open(image_path)
    kurikulum = ambil_data_kurikulum(prodi_name)
    
    prompt = (
        f"DATA KURIKULUM PRODI {prodi_name}:\n{kurikulum}\n\n"
        "TABEL MATRIKS REFERENSI KONFIRMASI NILAI FILKOM UNKLAB:\n"
        "| Nilai Angka | Huruf Mutu | Bobot | Keterangan Kelulusan |\n"
        "|   91 – 100   |     A      |  4.0  | Lulus (Sangat Baik)  |\n"
        "|   85 – 90    |     A-     |  3.7  | Lulus                |\n"
        "|   82 – 84    |     B+     |  3.3  | Lulus                |\n"
        "|   78 – 81    |     B      |  3.0  | Lulus (Baik)         |\n"
        "|   75 – 77    |     B-     |  2.7  | Lulus                |\n"
        "|   70 – 74    |     C+     |  2.3  | Lulus                |\n"
        "|   67 – 69    |     C      |  2.0  | Batas Minimal Lulus  |\n"
        "|   60 – 66    |     C-     |  1.7  | Tidak Lulus (Ulang)  |\n"
        "|   40 – 59    |     D      |  1.0  | Tidak Lulus (Ulang)  |\n"
        "|    0 – 39    |     F      |  0.0  | Tidak Lulus (Ulang)  |\n\n"
        "INSTRUKSI PEMINDAIAN OCR ULTRA-KETAT:\n"
        "1. Lakukan audit piksel gambar transkrip/KRS nilai mahasiswa.\n"
        "2. Terapkan VALIDASI SILANG LINTAS KOLOM (Cross-Referencing): Gunakan kolom pendukung seperti 'Nilai Angka', 'Bobot', atau 'Keterangan' pada baris gambar untuk memverifikasi Huruf Mutu.\n"
        "   - CONTOH UTAMA: Jika bentuk huruf terlihat seperti 'E' atau 'F' akibat resolusi rendah, namun kolom Bobot di sampingnya tertulis '3.3' or '3.0', Anda DILARANG KERAS menyimpulkan itu nilai E/F. Berdasarkan TABEL MATRIKS, Bobot 3.3 PASTI merupakan nilai B+ dan Bobot 3.0 PASTI merupakan nilai B.\n"
        "3. WAJIB ekstraksi kolom klasifikasi/tipe matkul pada gambar (Masing-masing baris pasti ada tanda Major / Basic / General).\n"
        "4. Susun hasil akhir ke dalam format draf kandidat (Wajib sertakan kategori di bagian ujung):\n"
        "   DRAF HASIL PEMBACAAN DOKUMEN:\n"
        "   - [KODE] Nama Mata Kuliah | Nilai Huruf | Kategori(Major/Basic/General)\n\n"
        "5. Tuliskan catatan kaki di paling bawah: 'Mohon periksa draf di atas. Apakah Pray membaca nilai Anda dengan benar?'"
    )
    
    try:
        print("🧠 [GEMINI VISION CORE]: Mengirimkan gambar dokumen ke Gemini Vision Endpoint...")
        response = client.models.generate_content(
            model='gemini-2.5-flash', contents=[prompt, img],
            config=types.GenerateContentConfig(system_instruction=KAPRODI_SYSTEM_PROMPT)
        )
        return remove_markdown_bold(response.text)
    except Exception as e:
        err_msg = str(e).lower()
        if any(keyword in err_msg for keyword in ["429", "503", "quota", "unavailable", "demand"]):
            print("⚠️ [SYSTEM WARNING]: Server Google Vision sibuk atau limit kuota (429/503).")
            return "⚠️ PROSES PEMINDAIAN TERTUNDA.\n━━━━━━━━━━━━━━━━━━━━━━━━\nServer pemindaian visual Gemini sedang mengalami antrean yang padat.\n\nSilakan kirimkan kembali foto dokumen Anda dalam 1 menit atau gunakan metode ketik manual! ⏳"
        print(f"❌ [GEMINI VISION CRASH]: Gagal mengeksekusi analisis multimodal gambar: {e}")
        raise e

def get_ai_response_from_pdf(file_path, prodi_name):
    """Memproses file PDF Transkrip Kumulatif secara utuh melalui Google Files API dengan proteksi crash penuh"""
    kurikulum = ambil_data_kurikulum(prodi_name)
    uploaded_file = None
    
    prompt = (
        f"DATA KURIKULUM PRODI {prodi_name}:\n{kurikulum}\n\n"
        "TABEL MATRIKS REFERENSI KONFIRMASI NILAI FILKOM UNKLAB:\n"
        "| Nilai Angka | Huruf Mutu | Bobot | Keterangan Kelulusan |\n"
        "|   91 – 100   |     A      |  4.0  | Lulus (Sangat Baik)  |\n"
        "|   85 – 90    |     A-     |  3.7  | Lulus                |\n"
        "|   82 – 84    |     B+     |  3.3  | Lulus                |\n"
        "|   78 – 81    |     B      |  3.0  | Lulus (Baik)         |\n"
        "|   75 – 77    |     B-     |  2.7  | Lulus                |\n"
        "|   70 – 74    |     C+     |  2.3  | Lulus                |\n"
        "|   67 – 69    |     C      |  2.0  | Batas Minimal Lulus  |\n"
        "|   60 – 66    |     C-     |  1.7  | Tidak Lulus (Ulang)  |\n"
        "|   40 – 59    |     D      |  1.0  | Tidak Lulus (Ulang)  |\n"
        "|    0 – 39    |     F      |  0.0  | Tidak Lulus (Ulang)  |\n\n"
        "INSTRUKSI EKSTRAKSI TRANSKRIP KUMULATIF PDF:\n"
        "1. Analisis seluruh riwayat halaman dokumen PDF transkrip kumulatif mahasiswa.\n"
        "2. Ekstrak seluruh mata kuliah yang telah diambil dari semester awal hingga akhir.\n"
        "3. Lakukan Cross-Referencing nilai huruf mutu dengan kolom angka/bobot yang tertera di dokumen berdasarkan TABEL MATRIKS resmi.\n"
        "4. Tentukan kategori matkul (Major / Basic / General) dengan mencocokkannya ke DATA KURIKULUM PRODI.\n"
        "5. Susun hasil akhir menjadi draf deterministik baris demi baris tanpa pembuka/penutup:\n"
        "   DRAF HASIL PEMBACAAN DOKUMEN:\n"
        "   - [KODE] Nama Mata Kuliah | Nilai Huruf | Kategori(Major/Basic/General)\n\n"
        "6. Wajib cantumkan catatan kaki di baris paling akhir: 'Mohon periksa draf di atas. Apakah Pray membaca nilai Anda dengan benar?'"
    )
    
    try:
        print(f"☁️ [GEMINI PDF CORE]: Mengunggah berkas PDF {file_path} ke Google Files Cloud API...")
        uploaded_file = client.files.upload(file=file_path)
        
        print("🧠 [GEMINI PDF CORE]: Memproses analisis data transkrip kumulatif utuh...")
        response = client.models.generate_content(
            model='gemini-2.5-flash', contents=[prompt, uploaded_file],
            config=types.GenerateContentConfig(system_instruction=KAPRODI_SYSTEM_PROMPT)
        )
        return remove_markdown_bold(response.text)
    except Exception as e:
        err_msg = str(e).lower()
        if any(keyword in err_msg for keyword in ["429", "503", "quota", "unavailable", "demand"]):
            print("⚠️ [SYSTEM WARNING]: Server Google PDF sibuk atau limit kuota (429/503).")
            return "⚠️ PROSES EKSTRAKSI PDF TERTUNDA.\n━━━━━━━━━━━━━━━━━━━━━━━━\nServer analisis dokumen Gemini sedang mengalami batasan kuota sementara atau lonjakan beban aktif.\n\nMohon tunggu sekitar 1 menit lalu upload kembali dokumen PDF Anda! ⏳"
        print(f"❌ [GEMINI PDF CRASH]: Gagal mengeksekusi analisis dokumen PDF: {e}")
        raise e
    finally:
        if uploaded_file:
            try:
                client.files.delete(name=uploaded_file.name)
                print("🗑️ [GEMINI CLOUD CLEANUP]: File temp di cloud Gemini API berhasil dihapus.")
            except Exception as cleanup_err:
                print(f"⚠️ [GEMINI CLOUD CLEANUP WARNING]: Gagal membersihkan file cloud: {cleanup_err}")