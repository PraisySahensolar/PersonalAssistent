# handlers/telegram_handlers.py
import os
import re
from telegram import Update
from telegram.ext import ContextTypes

from ai_service import catat_system_log, cari_mahasiswa, reset_mahasiswa_db, get_ai_response
from handlers.state_storage import user_states
from handlers.onboarding_handlers import handle_onboarding_steps
from handlers.academic_handlers import handle_academic_steps
from handlers.file_handlers import handle_files as imported_handle_files

handle_files = imported_handle_files

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    user_id = user.id
    user_name = user.first_name
    print(f"\n🚀 [COMMAND /START]: Menerima request start dari {user_name} ({user_id})")
    
    data_db = cari_mahasiswa(user_id)
    if data_db:
        print(f"⚡ [START RECOVERY SUCCESS]: Profil {data_db['nama_asli']} ditemukan di database! Memulihkan status aktif.")
        user_states[user_id] = {
            'step': 'FREE_CHAT', 
            'history': "", 
            'prodi': data_db['prodi'], 
            'nama_asli': data_db['nama_asli'],
            'semester': data_db['semester_aktif'], 
            'pendaftaran_selesai': True, 
            'temp_jawaban_ai': None,
            'ipk_sekarang': data_db['ipk_sekarang'], 
            'ipk_major': data_db['ipk_major'],
            'sks_lulus': data_db['sks_lulus'], 
            'sks_kontrak': data_db['sks_kontrak'], 
            'matkul_lulus': data_db['matkul_lulus'],
            'file_type': None,
            'failed_courses_input': ""
        }
        pesan_welcome = (
            f"Halo, selamat datang kembali {data_db['nama_asli']}! 👋\n"
            f"Pray mendeteksi Anda telah terdaftar sebagai mahasiswa resmi prodi {data_db['prodi']} Semester {data_db['semester_aktif']}.\n\n"
            f"Ada yang bisa saya bantu untuk peninjauan SKS kurikulum atau rencana kontrak KRS hari ini? 🚀"
        )
        await update.message.reply_text(pesan_welcome)
        catat_system_log("INFO", "AUTHENTICATION", f"User {data_db['nama_asli']} ({user_id}) auto-login via /start")
        return

    user_states[user_id] = {
        'step': 'TANYA_NAMA', 'history': '', 'prodi': 'FILKOM', 'nama_asli': None, 'semester': None,
        'pendaftaran_selesai': False, 'temp_jawaban_ai': None, 'ipk_sekarang': 0.0, 'ipk_major': 0.0,
        'sks_lulus': 0, 'sks_kontrak': 0, 'matkul_lulus': "", 'file_type': None, 'failed_courses_input': ""
    }
    
    pesan = (
        f"Halo {user_name}! Saya Pray, Virtual Kaprodi AI FILKOM Unklab.🚀\n\n"
        "Untuk konsultasi KRS personal, silakan masukkan NAMA LENGKAP Anda.\n\n"
        "💡 Tips: Anda juga bisa LANGSUNG BERTANYA soal kurikulum, skripsi, atau SKS kapan saja tanpa daftar!"
    )
    await update.message.reply_text(pesan)
    catat_system_log("INFO", "AUTHENTICATION", f"User {user_name} ({user_id}) memicu fungsi /start awal")

async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    user_name = update.message.from_user.first_name
    print(f"\n⚙️ [HARD RESET]: Mahasiswa {user_name} ({user_id}) meminta factory reset memori.")
    
    if user_id in user_states:
        del user_states[user_id]
    sukses_db = reset_mahasiswa_db(user_id)
    
    if sukses_db:
        pesan = (
            "🔄 FACTORY RESET BERHASIL!\n━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "Seluruh memori obrolan di RAM dan data profil Anda di Supabase telah dihapus bersih.\n\n"
            "Silakan ketik ulang `/start` untuk memulai pendaftaran segar dari awal!"
        )
    else:
        pesan = "⚠️ Sinkronisasi RAM bersih, namun Supabase mengalami kendala. Sila ketik `/start` kembali."
    await update.message.reply_text(pesan)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    user_name = update.message.from_user.first_name
    user_text = update.message.text
    
    if user_id not in user_states:
        print(f"\n🔍 [RAM EMPTY]: Memori RAM kosong akibat restart server. Mencari data {user_name}...")
        data_db = cari_mahasiswa(user_id)
        if data_db:
            user_states[user_id] = {
                'step': 'FREE_CHAT', 'history': "", 'prodi': data_db['prodi'], 'nama_asli': data_db['nama_asli'],
                'semester': data_db['semester_aktif'], 'pendaftaran_selesai': True, 'temp_jawaban_ai': None,
                'ipk_sekarang': data_db['ipk_sekarang'], 'ipk_major': data_db['ipk_major'],
                'sks_lulus': data_db['sks_lulus'], 'sks_kontrak': data_db['sks_kontrak'], 'matkul_lulus': data_db['matkul_lulus'],
                'file_type': None, 'failed_courses_input': ""
            }
        else:
            user_states[user_id] = {
                'step': 'TANYA_NAMA', 'history': '', 'prodi': 'FILKOM', 'nama_asli': None, 'semester': None, 
                'pendaftaran_selesai': False, 'temp_jawaban_ai': None, 'matkul_lulus': "", 'file_type': None, 'failed_courses_input': ""
            }
    
    state_data = user_states[user_id]
    step = state_data.get('step')
    print(f"\n💬 [INCOMING CHAT]: Mahasiswa: {user_name} ({user_id}) | Step: {step}")
    catat_system_log("INFO", "USER_CHAT", f"Mahasiswa: {user_name} ({user_id}) | Step: {step} | Teks: {user_text}")

    if user_text.lower().strip() in ["lanjut daftar", "pendaftaran baru", "registrasi", "daftar ulang"]:
        user_states[user_id]['step'] = 'TANYA_NAMA'
        user_states[user_id]['pendaftaran_selesai'] = False
        await update.message.reply_text("Baik, mari kita mulai kembali proses pendaftaran resmi. Silakan masukkan NAMA LENGKAP Anda:")
        return

    kata_kunci_akademik = ["kurikulum", "sks", "lulus", "matkul", "mata kuliah", "skripsi", "skipsi", "bimbingan", "krs", "transkrip", "nilai", "ipk", "semester", "tengkar", "berkelahi", "sakit", "asrama", "kemahasiswaan", "keuangan", "klinik", "deano"]
    is_pertanyaan_langsung = any(keyword in user_text.lower() for keyword in kata_kunci_akademik) or "?" in user_text

    if is_pertanyaan_langsung and not state_data.get('pendaftaran_selesai', False):
        kata_kunci_personal = ["untuk saya", "jadwal saya", "krs saya", "nilai saya", "23 sks", "24 sks", "paket maksimal", "saya siapa", "prodi apa", "semester berapa"]
        if any(k in user_text.lower() for k in kata_kunci_personal) and not any(p in user_text.lower() for p in ["skripsi", "skipsi", "judul", "bimbingan", "proposal", "dekan", "kaprodi", "masalah", "keluarga", "tengkar", "berkelahi", "sakit", "asrama", "nama"]) and step != 'FREE_CHAT':
            await update.message.reply_text("⚠️ INFO KAPRODI\n━━━━━━━━━━━━━━━━━━━━━━━━\nUntuk memeriksa profil akademik atau analisis paket SKS kuota maksimal Anda, sila masukkan NAMA LENGKAP Anda di bawah ini:")
            user_states[user_id]['step'] = 'TANYA_NAMA'
            return
        
        pesan_tunggu = await update.message.reply_text("Pray sedang meninjau panduan akademik FILKOM... 📂")
        
        prodi_deteksi = state_data.get('prodi', 'FILKOM')
        if "sistem informasi" in user_text.lower() or re.search(r'\bsi\b', user_text.lower()): prodi_deteksi = "Sistem Informasi"
        elif "teknologi informasi" in user_text.lower() or re.search(r'\bti\b', user_text.lower()): prodi_deteksi = "Teknologi Informasi"
        elif "informatika" in user_text.lower() or re.search(r'\bif\b', user_text.lower()): prodi_deteksi = "Informatika"
        
        jawaban = get_ai_response(user_text, prodi_deteksi, history="", semester_aktif=state_data.get('semester'), nama_mahasiswa=state_data.get('nama_asli'), matkul_lulus_db=state_data.get('matkul_lulus', ''))
        await pesan_tunggu.edit_text(jawaban + "\n\n💡 Ketik 'lanjut daftar' jika ingin menganalisis paket SKS asli.")
        return

    # DELEGASI LOGIKA STATE KE SUBMODUL SEPERTI STANDAR ENTERPRISE
    if step in ['TANYA_NAMA', 'TANYA_PRODI', 'TANYA_SEMESTER', 'TANYA_PLACEMENT_TEST']:
        await handle_onboarding_steps(update, context, user_id, user_name, user_text, state_data)
    elif step in ['KONFIRMASI_NILAI', 'MENUNGGU_FILE', 'TANYA_MATKUL_GAGAL', 'FREE_CHAT']:
        await handle_academic_steps(update, context, user_id, user_name, user_text, state_data)