# handlers/file_handlers.py
import os
from telegram import Update
from telegram.ext import ContextTypes
from ai_service import (
    get_ai_response_from_image, get_ai_response_from_pdf, 
    catat_system_log, ekstraksi_ipk_sks
)
from handlers.state_storage import user_states

async def handle_files(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    user_name = update.message.from_user.first_name
    state_data = user_states.get(user_id, {})
    prodi = state_data.get('prodi', 'Informatika')

    print(f"\n📁 [FILE RECEIVED]: Menerima kiriman lembar berkas dari {user_name} ({user_id})")
    catat_system_log("INFO", "USER_FILE", f"User {user_name} mengirimkan berkas foto/dokumen.")
    pesan_tunggu = await update.message.reply_text("Berkas diterima. Sedang memproses pemindaian dokumen asli... 🔬")
    
    try:
        document = update.message.document
        photo = update.message.photo
        
        # JALUR 1: DETEKSI DOKUMEN NATIVE PDF (TRANSKRIP KUMULATIF)
        if document and document.mime_type == 'application/pdf':
            user_states[user_id]['file_type'] = 'pdf'
            file = await document.get_file()
            file_path = f"temp_{user_id}.pdf"
            await file.download_to_drive(file_path)
            print(f"💾 [LOCAL SAVE]: PDF berhasil di-cache sementara ke path lokal: {file_path}")
            jawaban_ai = get_ai_response_from_pdf(file_path, prodi)
            
        # JALUR 2: FALLBACK DETEKSI FOTO / GAMBAR KHS SEMESTER TERAKHIR
        else:
            user_states[user_id]['file_type'] = 'photo'
            file = await update.message.photo[-1].get_file() if photo else await update.message.document.get_file()
            file_path = f"temp_{user_id}.jpg"
            await file.download_to_drive(file_path)
            print(f"💾 [LOCAL SAVE]: Gambar berhasil di-cache sementara ke path lokal: {file_path}")
            jawaban_ai = get_ai_response_from_image(file_path, prodi)

        ipk_g, ipk_m, sks_l = ekstraksi_ipk_sks(jawaban_ai)
        
        user_states[user_id]['step'] = 'KONFIRMASI_NILAI'
        user_states[user_id]['temp_jawaban_ai'] = jawaban_ai
        
        pesan_konfirmasi = (
            f"{jawaban_ai}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📊 **RINGKASAN AKADEMIK VALID (PYTHON ENGINE):**\n"
            f"✅ SKS Lulus: {sks_l} SKS | IPK Gen: {ipk_g:.2f} | IPK Major: {ipk_m:.2f}\n\n"
            f"Apakah draf data hasil pembacaan Pray di atas sudah 100% BENAR?\n\n"
            f"👉 Ketik **BENAR** jika sesuai.\n"
            f"👉 Ketik **SALAH** jika keliru."
        )
        await pesan_tunggu.edit_text(pesan_konfirmasi)
        print(f"🤖 [PRAY - EVALUATION MODE]: Menunggu input persetujuan konfirmasi draf dari {user_name}.")
        
        if os.path.exists(file_path): 
            os.remove(file_path)
            print("🗑️ [LOCAL CLEANUP]: Berkas sementara berhasil dihapus.")
            
    except Exception as e:
        print(f"❌ ERROR CRASH FILE HANDLER: {e}")
        catat_system_log("ERROR", "FILE_HANDLER", f"Crash saat memproses berkas: {str(e)}")
        await update.message.reply_text("Gagal memproses berkas. Pastikan kualitas dokumen atau foto jelas, tegak, dan tidak buram.")