# services/db_service.py
import os
import logging
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

# 📊 MERGE SUCCESS: Mengadopsi Setup Logger Terminal dari database.py asli kamu
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Inisialisasi tunggal koneksi Supabase Client
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

def catat_system_log(level: str, modul: str, pesan: str):
    """Mencatat aktivitas operasional bot secara otomatis ke tabel public.system_logs Supabase dan Terminal"""
    try:
        supabase.table("system_logs").insert({
            "level": level, "modul": modul, "pesan": pesan
        }).execute()
        
        # Menggunakan logger bawaan kamu untuk output terminal yang estetik
        if level.upper() == "ERROR":
            logger.error(f"[{modul}]: {pesan}")
        else:
            logger.info(f"[{modul}]: {pesan}")
            
    except Exception as e:
        logger.error(f"Gagal mencatat log ke DB Supabase: {e}")

def simpan_mahasiswa(telegram_id: int, nama: str, prodi_name: str, ipk_general: float = 0.0, ipk_major: float = 0.0, sks_lulus: int = 0, semester_aktif: int = 1, sks_kontrak: int = 0, matkul_lulus_teks: str = ""):
    """Menyimpan atau memperbarui (upsert) profil data akademik mahasiswa ke Supabase"""
    prodi_map = {"informatika": 1, "sistem informasi": 2, "teknologi informasi": 3}
    prodi_id = prodi_map.get(prodi_name.lower(), 1)
    
    logger.info(f"[DATABASE]: Mencoba sinkronisasi data mahasiswa {nama} ke Supabase...")
    try:
        supabase.table("mahasiswa").upsert({
            "telegram_id": str(telegram_id),
            "nama": nama,
            "prodi_id": prodi_id,
            "ipk_sekarang": ipk_general,
            "ipk_major": ipk_major,
            "sks_lulus": sks_lulus,
            "semester_aktif": semester_aktif,
            "sks_kontrak": sks_kontrak,
            "matkul_lulus": matkul_lulus_teks
        }).execute()
        
        logger.info(f"[DATABASE SUCCESS]: Sinkronisasi data {nama} (Sem: {semester_aktif} | IPK Gen: {ipk_general} | IPK Maj: {ipk_major}) BERHASIL!")
        catat_system_log("INFO", "DATABASE", f"Berhasil sinkronisasi profil mahasiswa: {nama} ({telegram_id})")
    except Exception as e:
        catat_system_log("ERROR", "DATABASE", f"Gagal upsert mahasiswa {telegram_id}: {str(e)}")

def cari_mahasiswa(telegram_id: int):
    """Mencari profil lengkap mahasiswa di Supabase untuk mengaktifkan Auto-Login"""
    logger.info(f"[DATABASE]: Melakukan lookup telegram_id {telegram_id}...")
    try:
        response = supabase.table("mahasiswa").select("*").eq("telegram_id", str(telegram_id)).execute()
        if response.data:
            m = response.data[0]
            prodi_reverse_map = {1: "Informatika", 2: "Sistem Informasi", 3: "Teknologi Informasi"}
            logger.info(f"[DATABASE]: Profil terautentikasi otomatis atas nama {m['nama']}.")
            return {
                "nama_asli": m["nama"],
                "prodi": prodi_reverse_map.get(m["prodi_id"], "Informatika"),
                "ipk_sekarang": float(m["ipk_sekarang"]) if m["ipk_sekarang"] else 0.0,
                "ipk_major": float(m["ipk_major"]) if m.get("ipk_major") else 0.0,
                "sks_lulus": int(m["sks_lulus"]) if m["sks_lulus"] else 0,
                "semester_aktif": int(m["semester_aktif"]) if m.get("semester_aktif") else 1,
                "sks_kontrak": int(m["sks_kontrak"]) if m.get("sks_kontrak") else 0,
                "matkul_lulus": m.get("matkul_lulus", "")
            }
        logger.warning(f"[DATABASE]: Telegram ID {telegram_id} belum terdaftar.")
    except Exception as e:
        logger.error(f"[DATABASE CRASH]: Terjadi malafungsi pembacaan tabel mahasiswa: {e}")
    return None

def reset_mahasiswa_db(telegram_id: int):
    """Menghapus total baris data mahasiswa dari Supabase untuk keperluan Factory Reset"""
    logger.info(f"[DATABASE]: Memproses perintah hapus data mahasiswa ID {telegram_id}...")
    try:
        supabase.table("mahasiswa").delete().eq("telegram_id", str(telegram_id)).execute()
        logger.info(f"[DATABASE SUCCESS]: Data ID {telegram_id} bersih total dari cloud!")
        catat_system_log("INFO", "DATABASE", f"Factory reset data mahasiswa: {telegram_id}")
        return True
    except Exception as e:
        logger.error(f"[DATABASE ERROR]: Gagal menghapus baris data mahasiswa: {e}")
        return False