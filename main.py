# main.py
import os
from dotenv import load_dotenv
from telegram.ext import Application, CommandHandler, MessageHandler, filters
from telegram.request import HTTPXRequest

from handlers.telegram_handlers import start, handle_message, handle_files, reset_command

# Memuat konfigurasi utama token Telegram
load_dotenv()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")

def main():
    """Inisialisasi server daemon polling Telegram dengan jaring pengaman timeout"""
    # Mengunci network timeout 30 detik agar bot stabil saat internet melambat
    tenggat_waktu = HTTPXRequest(connect_timeout=30.0, read_timeout=30.0)
    
    # Inisialisasi Builder bot Telegram
    app = Application.builder().token(TELEGRAM_TOKEN).request(tenggat_waktu).build()
    
    # Registrasi handler pengait alur Telegram lifecycle
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reset", reset_command)) # 🚀 PERBAIKAN: Mengaktifkan komando /reset data
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL, handle_files))
    
    print("======================================================================")
    print("✅ Virtual Kaprodi Bot (Pray) AKTIF & TERSEGMENTASI SECARA MODULAR!")
    print("======================================================================")
    
    # Menjalankan Polling bot
    app.run_polling(bootstrap_retries=5)

if __name__ == "__main__":
    main()