# handlers/onboarding_handlers.py
import re
from telegram import Update
from telegram.ext import ContextTypes
from ai_service import get_ai_response, simpan_mahasiswa
from handlers.state_storage import user_states

async def handle_onboarding_steps(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int, user_name: str, user_text: str, state_data: dict):
    step = state_data.get('step')
    
    if step == 'TANYA_NAMA':
        if len(user_text.strip()) < 2:
            await update.message.reply_text("⚠️ Nama terlalu pendek. Silakan masukkan nama lengkap Anda:")
            return
        user_states[user_id]['nama_asli'] = user_text
        user_states[user_id]['step'] = 'TANYA_PRODI'
        await update.message.reply_text("Ketik nama prodi Anda (Informatika / Sistem Informasi / Teknologi Informasi):")
        print("🤖 [PRAY LOG]: Menanyakan Program Studi.")
        
    elif step == 'TANYA_PRODI':
        prodi_input = user_text.lower().strip()
        if prodi_input in ["informatika", "info", "if"]: 
            user_states[user_id]['prodi'] = 'Informatika'
        elif prodi_input in ["sistem informasi", "si"]: 
            user_states[user_id]['prodi'] = 'Sistem Informasi'
        elif prodi_input in ["teknologi informasi", "ti"]: 
            user_states[user_id]['prodi'] = 'Teknologi Informasi'
        else:
            await update.message.reply_text("⚠️ Pilihan prodi tidak dikenali. Silakan ketik: Informatika, Sistem Informasi, atau Teknologi Informasi.")
            return 
        user_states[user_id]['step'] = 'TANYA_SEMESTER'
        await update.message.reply_text("Sekarang masuk Semester berapa?")
        print("🤖 [PRAY LOG]: Menanyakan Angka Semester.")

    elif step == 'TANYA_SEMESTER':
        angka = re.findall(r'\d+', user_text)
        if not angka:
            await update.message.reply_text("⚠️ Silakan masukkan angka semester Anda (Contoh: 1, 2, atau 3):")
            return

        semester = int(angka[0])
        if semester < 1 or semester > 14:
            await update.message.reply_text("⚠️ Batas studi S1 di Unklab adalah Semester 1 sampai 14. Silakan masukkan angka semester yang valid:")
            return

        user_states[user_id]['semester'] = semester

        if semester == 1:
            print(f"👶 [MABA DETECTED]: Mengarahkan {user_name} ke gerbang pengisian Placement Test.")
            user_states[user_id]['step'] = 'TANYA_PLACEMENT_TEST'
            pesan_test = (
                "Selamat datang Mahasiswa Baru FILKOM! 👶\n\n"
                "Sebelum Pray merumuskan paket KRS Semester 1 Anda, silakan masukkan hasil Placement Test Matematika dan Bahasa Inggris Anda.\n\n"
                "👉 Contoh ketik: Matematika Lulus Diskrit, Inggris Lulus Intermediate\n"
                "👉 Jika hasil reguler ketik: Matematika Dasar, Inggris Pemula"
            )
            await update.message.reply_text(pesan_test)
        else:
            user_states[user_id]['step'] = 'MENUNGGU_FILE'
            pesan_tagih = (
                f"Silakan kirimkan berkas hasil studi Anda:\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📄 PILIHAN 1 (Sangat Disarankan): Kirimkan dokumen PDF Transkrip Nilai Kumulatif Anda (dari Semester 1 hingga Semester {semester-1}).\n"
                f"📸 PILIHAN 2: Kirimkan foto lembar KHS/KRS Semester {semester-1} Anda.\n\n"
                f"💡 Tips: Menggunakan berkas PDF Transkrip Kumulatif membantu Pray mendeteksi riwayat nilai Anda secara utuh agar tidak merekomendasikan ulang mata kuliah semester bawah yang sudah lulus!"
            )
            await update.message.reply_text(pesan_tagih)
            print(f"🤖 [PRAY LOG]: Menodong berkas akademik untuk Semester {semester-1}.")

    elif step == 'TANYA_PLACEMENT_TEST':
        print(f"🔬 [PLACEMENT AUDIT]: Mengevaluasi nilai tes masuk khusus untuk ID {user_id}.")
        prodi = state_data.get('prodi', 'Informatika')
        nama_mhs = state_data.get('nama_asli')
        
        pesan_tunggu = await update.message.reply_text("Pray sedang mencocokkan hasil tes dengan matriks kurikulum prasyarat... 🧮")
        
        prompt_maba = (
            f"Mahasiswa baru tingkat Semester 1 dengan hasil Placement Test masuk: '{user_text}'.\n\n"
            "TUGAS ANDA:\n"
            "1. Berikan rekomendasi paket mata kuliah Semester 1 resmi yang disesuaikan dengan aturan penempatan tersebut.\n"
            "2. Jika mereka Lulus Diskrit Matematika, tegaskan bahwa mereka BEBAS dari Matematika Diskrit di Semester 2.\n"
            "3. Susun jadwal berjenjang Bahasa Inggris mereka hingga memenuhi target minimal SKS rumpun."
        )
        
        jawaban = get_ai_response(prompt_maba, prodi, history="", semester_aktif=1, nama_mahasiswa=nama_mhs, matkul_lulus_db=user_text)
        await pesan_tunggu.edit_text(jawaban)
        
        user_states[user_id]['step'] = 'FREE_CHAT'
        user_states[user_id]['pendaftaran_selesai'] = True
        user_states[user_id]['matkul_lulus'] = f"Kondisi Awal Placement Test: {user_text}\n"
        user_states[user_id]['history'] += f"\nAI: {jawaban}\n"
        user_states[user_id]['file_type'] = None
        user_states[user_id]['failed_courses_input'] = ""
        
        simpan_mahasiswa(user_id, nama_mhs, prodi, ipk_general=0.0, ipk_major=0.0, sks_lulus=0, semester_aktif=1, sks_kontrak=20, matkul_lulus_teks=f"Placement Test: {user_text}")
        print("💾 [DB SYNC SUCCESS]: Data maba beserta rekam placement test berhasil dikunci di Supabase.")