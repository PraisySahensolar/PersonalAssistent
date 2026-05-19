# handlers/academic_handlers.py
import re
from telegram import Update
from telegram.ext import ContextTypes
from ai_service import (
    get_ai_response, simpan_mahasiswa, 
    ekstraksi_ipk_sks, ekstraksi_sks_dari_rekomendasi,
    gabungkan_draf_nilai
)
from handlers.state_storage import user_states, info_nilai_terdeteksi

async def handle_academic_steps(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int, user_name: str, user_text: str, state_data: dict):
    step = state_data.get('step')
    prodi = state_data.get('prodi', 'Informatika')
    nama_mhs = state_data.get('nama_asli')
    semester_aktif = state_data.get('semester', 2)
    matkul_lulus_aktif = state_data.get('matkul_lulus', '')
    history = state_data.get('history', '')

    if step == 'KONFIRMASI_NILAI':
        draf_teks = state_data.get('temp_jawaban_ai', '')
        if any(setuju in user_text.lower() for setuju in ["benar", "ya", "yes", "betul", "ok", "oke"]):
            print(f"✅ [VALIDASI USER - APPROVE]: {user_name} menyetujui draf OCR.")
            
            # 🚀 PROSES MELEBURKAN DATA MENJADI KUMULATIF ACUMULATIVE
            draf_lama = state_data.get('matkul_lulus', '')
            draf_kumulatif = gabungkan_draf_nilai(draf_lama, draf_teks)
            
            # 🚀 HITUNG METRIK BARU BERDASARKAN AKUMULASI UTUH
            ipk_g, ipk_m, sks_l = ekstraksi_ipk_sks(draf_kumulatif)
            
            user_states[user_id]['ipk_sekarang'] = ipk_g
            user_states[user_id]['ipk_major'] = ipk_m
            user_states[user_id]['sks_lulus'] = sks_l
            user_states[user_id]['matkul_lulus'] = draf_kumulatif
            user_states[user_id]['history'] += f"\nKONDISI KUMULATIF ACADEMY MAHASISWA:\n{draf_kumulatif}\n"
            
            simpan_mahasiswa(user_id, nama_mhs, prodi, ipk_general=ipk_g, ipk_major=ipk_m, sks_lulus=sks_l, semester_aktif=semester_aktif, sks_kontrak=0, matkul_lulus_teks=draf_kumulatif)
            
            # 🚀 SISTEM HYBRID INTERSEPTOR: Hadang jika menggunakan FOTO KHS dan sudah Semester 3 ke atas
            file_type = user_states[user_id].get('file_type', 'photo')
            if file_type == 'photo' and int(semester_aktif) > 2:
                user_states[user_id]['step'] = 'TANYA_MATKUL_GAGAL'
                pesan_interseptor = (
                    "━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    "⚠️ **PENGECEKAN RIWAYAT SEMESTER BAWAH**\n"
                    f"Pray melihat Anda sekarang berada di Semester {semester_aktif}.\n"
                    "Karena Anda mengirimkan foto KHS semester terakhir, Pray perlu memastikan riwayat sebelumnya.\n\n"
                    "Apakah ada mata kuliah wajib dari semester-semester bawah yang **BELUM LULUS** (Nilai D/E/F) atau **BELUM PERNAH DIAMBIL**?\n\n"
                    "👉 Ketik **TIDAK ADA** jika riwayat Anda bersih (Lulus semua minimal C).\n"
                    "👉 Jika ada, **ketik kode atau nama matkulnya** (Contoh: *IF1221, Struktur Data, Kalkulus*)"
                )
                await update.message.reply_text(pesan_interseptor)
                return
            
            # JALUR BYPASS: Jika menggunakan PDF Kumulatif / Mahasiswa Baru Semester 2
            user_states[user_id]['step'] = 'FREE_CHAT'
            user_states[user_id]['pendaftaran_selesai'] = True
            
            pesan_tunggu = await update.message.reply_text("Data diamankan. Merumuskan paket rekomendasi KRS terbaik... 🧠")
            jawaban_krs = get_ai_response("Berikan rekomendasi paket mata kuliah resmi sekarang.", prodi, history="", semester_aktif=semester_aktif, nama_mahasiswa=nama_mhs, matkul_lulus_db=draf_kumulatif, ipk_g=ipk_g, ipk_m=ipk_m)
            await pesan_tunggu.edit_text(jawaban_krs)
            
            sks_kontrak_baru = ekstraksi_sks_dari_rekomendasi(jawaban_krs)
            if sks_kontrak_baru > 0:
                print(f"🎛️ [AUTO-SYNC CONTRACT]: Sinkronisasi otomatis beban {sks_kontrak_baru} SKS kontrak baru ke DB Supabase.")
                simpan_mahasiswa(user_id, nama_mhs, prodi, ipk_general=ipk_g, ipk_major=ipk_m, sks_lulus=sks_l, semester_aktif=semester_aktif, sks_kontrak=sks_kontrak_baru, matkul_lulus_teks=draf_kumulatif)
                user_states[user_id]['sks_kontrak'] = sks_kontrak_baru
            return
        else:
            print(f"⚠️ [VALIDASI USER - REJECTED]: {user_name} menyatakan draf OCR salah. Fallback manual.")
            user_states[user_id]['step'] = 'MENUNGGU_FILE'
            pesan_fallback = (
                "⚠️ PRAY MOHON MAAF\n━━━━━━━━━━━━━━━━━━━━━━━━\n"
                "Kualitas gambar dokumen tampaknya membuat kecerdasan visual saya keliru membaca huruf mutu.\n\n"
                "Untuk menghindari anomali data, silakan ketik langsung daftar mata kuliah beserta nilaimu saat ini di sini!\n"
                "👉 Contoh ketik: Alpro A, Kalkulus B, PTI B+"
            )
            await update.message.reply_text(pesan_fallback)
            return

    # 🚀 BLOCK STATE INTERSEPTOR: Penguncian Input Riwayat Gagal Manual Mahasiswa
    elif step == 'TANYA_MATKUL_GAGAL':
        if user_text.lower().strip() in ["tidak ada", "tidak", "none", "aman"]:
            user_states[user_id]['failed_courses_input'] = ""
            catat_teks = "\nCatatan: Mahasiswa menyatakan sudah lulus semua matkul semester bawah.\n"
        else:
            user_states[user_id]['failed_courses_input'] = user_text
            catat_teks = f"\nMATA KULIAH WAJIB SEMESTER BAWAH YANG BELUM LULUS / WAJIB RE-TAKE: {user_text}\n"
        
        user_states[user_id]['step'] = 'FREE_CHAT'
        user_states[user_id]['pendaftaran_selesai'] = True
        user_states[user_id]['history'] += catat_teks
        
        pesan_tunggu = await update.message.reply_text("Catatan disimpan! Sekarang merumuskan paket rekomendasi KRS terbaik dengan memprioritaskan mata kuliah tertinggal... 🧠")
        
        prompt_krs = "Berikan rekomendasi paket mata kuliah resmi sekarang."
        if user_states[user_id]['failed_courses_input']:
            prompt_krs += f" UTAMAKAN/WAJIBKAN mata kuliah semester bawah yang belum lulus berikut dimasukkan ke slot SKS semester ini: {user_states[user_id]['failed_courses_input']}."
        
        ipk_g = user_states[user_id]['ipk_sekarang']
        ipk_m = user_states[user_id]['ipk_major']
        sks_l = user_states[user_id]['sks_lulus']
        draf_kumulatif = user_states[user_id].get('matkul_lulus', '')
        
        jawaban_krs = get_ai_response(prompt_krs, prodi, history=user_states[user_id]['history'], semester_aktif=semester_aktif, nama_mahasiswa=nama_mhs, matkul_lulus_db=draf_kumulatif, ipk_g=ipk_g, ipk_m=ipk_m)
        await pesan_tunggu.edit_text(jawaban_krs)
        
        sks_kontrak_baru = ekstraksi_sks_dari_rekomendasi(jawaban_krs)
        if sks_kontrak_baru > 0:
            print(f"🎛️ [AUTO-SYNC CONTRACT]: Sinkronisasi otomatis beban {sks_kontrak_baru} SKS kontrak baru ke DB Supabase.")
            simpan_mahasiswa(user_id, nama_mhs, prodi, ipk_general=ipk_g, ipk_major=ipk_m, sks_lulus=sks_l, semester_aktif=semester_aktif, sks_kontrak=sks_kontrak_baru, matkul_lulus_teks=draf_kumulatif)
            user_states[user_id]['sks_kontrak'] = sks_kontrak_baru
        return

    elif step == 'MENUNGGU_FILE':
        if len(user_text.split()) < 2 or not info_nilai_terdeteksi(user_text):
            print("⚠️ [VALIDATION WARNING]: Input transkrip manual tidak memenuhi kualifikasi regex.")
            await update.message.reply_text("⚠️ Format tidak dikenali. Mohon ketik daftar mata kuliah beserta nilai Anda dengan jelas (Contoh: Alpro A, Kalkulus B, PTI B+):")
            return

        pesan_tunggu = await update.message.reply_text("Sedang menghitung perkiraan IPK dan mengevaluasi transkrip Anda... 🧮")
        prompt_manual = f"User input manual: '{user_text}'. Susun format draf: [KODE] Nama Matkul | Nilai | Kategori(Major/Basic/General)"
        jawaban = get_ai_response(prompt_manual, prodi, history, nama_mahasiswa=nama_mhs, matkul_lulus_db="")
        
        # 🚀 JALUR MANUAL KUMULATIF: Gabungkan teks ketikan baru ke riwayat database lama
        draf_lama = state_data.get('matkul_lulus', '')
        draf_kumulatif = gabungkan_draf_nilai(draf_lama, jawaban)
        await pesan_tunggu.edit_text(draf_kumulatif)
        
        ipk_g, ipk_m, sks_l = ekstraksi_ipk_sks(draf_kumulatif)
        user_states[user_id]['step'] = 'FREE_CHAT'
        user_states[user_id]['pendaftaran_selesai'] = True
        user_states[user_id]['ipk_sekarang'] = ipk_g
        user_states[user_id]['ipk_major'] = ipk_m
        user_states[user_id]['sks_lulus'] = sks_l
        user_states[user_id]['matkul_lulus'] = draf_kumulatif
        user_states[user_id]['history'] += f"\nKONDISI KUMULATIF MAHASISWA SAAT INI:\n{draf_kumulatif}\n"
        user_states[user_id]['file_type'] = None
        user_states[user_id]['failed_courses_input'] = ""
        
        simpan_mahasiswa(user_id, nama_mhs, prodi, ipk_general=ipk_g, ipk_major=ipk_m, sks_lulus=sks_l, semester_aktif=semester_aktif, sks_kontrak=0, matkul_lulus_teks=draf_kumulatif)
        print("🤖 [PRAY LOG]: Sukses memproses pendaftaran manual teks kumulatif.")

    elif step == 'FREE_CHAT':
        match_semester = re.search(r'(?:naik|masuk|pindah|sekarang|sudah)\s+semester\s+(\d+)', user_text.lower())
        if match_semester:
            target_semester = int(match_semester.group(1))
            if target_semester > 1:
                print(f"🚨 [AUDIT LOCKDOWN]: Mengunci gerbang status {user_name} karena naik ke semester {target_semester}")
                user_states[user_id]['semester'] = target_semester
                user_states[user_id]['step'] = 'MENUNGGU_FILE'
                user_states[user_id]['pendaftaran_selesai'] = False
                
                pesan_tagih_krs = (
                    f"🔹 UPDATE STATUS ACADEMY\n━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"Selamat atas kenaikan semesternya, {nama_mhs}! Berdasarkan panduan FILKOM, "
                    f"karena Anda sekarang masuk **Semester {target_semester}**, saya wajib mengaudit hasil studi Anda terlebih dahulu. 📊\n\n"
                    f"Silakan kirimkan dokumen **PDF Transkrip Nilai Kumulatif** Anda atau foto lembar **KRS/KHS Semester {target_semester-1}** Anda.\n\n"
                    f"⌨️ OPSI MANUAL:\nJika tidak ada berkas, Anda bisa langsung ketik daftar mata kuliah beserta nilainya di sini!"
                )
                await update.message.reply_text(pesan_tagih_krs)
                return

        if "sistem informasi" in user_text.lower() or re.search(r'\bsi\b', user_text.lower()):
            if "skripsi" not in user_text.lower() and "skipsi" not in user_text.lower(): prodi = "Sistem Informasi"
        elif "teknologi informasi" in user_text.lower() or re.search(r'\bti\b', user_text.lower()): prodi = "Teknologi Informasi"

        pesan_tunggu = await update.message.reply_text("Kaprodi AI sedang merumuskan saran akademik terbaik untukmu... 🧠")
        
        # Injeksi berkas kegagalan/re-take jika terdata manual ke dalam jalannya obrolan konsultasi bebas
        konteks_pembicaraan = user_text
        if user_states[user_id].get('failed_courses_input'):
            konteks_pembicaraan += f" (Catatan Akademik Tambahan: Mahasiswa menginformasikan memiliki mata kuliah semester bawah yang belum lulus/harus diulang yaitu: {user_states[user_id]['failed_courses_input']})"
            
        jawaban = get_ai_response(konteks_pembicaraan, prodi, history=history, semester_aktif=semester_aktif, nama_mahasiswa=nama_mhs, matkul_lulus_db=matkul_lulus_aktif, ipk_g=state_data.get('ipk_sekarang', 0.0), ipk_m=state_data.get('ipk_major', 0.0))
        await pesan_tunggu.edit_text(jawaban)
        
        sks_kontrak_baru = ekstraksi_sks_dari_rekomendasi(jawaban)
        if sks_kontrak_baru > 0:
            print(f"🎛️ [SKS AUTO-UPDATE]: Menyimpan beban kontrak berjalan baru {sks_kontrak_baru} SKS ke Supabase.")
            simpan_mahasiswa(user_id, nama_mhs, prodi, ipk_general=state_data.get('ipk_sekarang', 0.0), ipk_major=state_data.get('ipk_major', 0.0), sks_lulus=state_data.get('sks_lulus', 0), semester_aktif=semester_aktif, sks_kontrak=sks_kontrak_baru, matkul_lulus_teks=matkul_lulus_aktif)
            user_states[user_id]['sks_kontrak'] = sks_kontrak_baru
            
        print("🤖 [PRAY LOG]: Sukses memproses respons chat bebas.")
        user_states[user_id]['history'] += f"\nUSER: {user_text}\nKAPRODI: {jawaban}\n"