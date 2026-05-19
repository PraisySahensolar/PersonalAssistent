# handlers/state_storage.py
import re

# Kamar penampung State Alur Percakapan Mahasiswa di RAM lokal laptop secara terpusat
user_states = {}

# Daftar State Alur yang digunakan dalam sistem (Sebagai Referensi Developer):
# - TANYA_NAMA
# - TANYA_PRODI
# - TANYA_SEMESTER
# - TANYA_PLACEMENT_TEST
# - MENUNGGU_FILE
# - KONFIRMASI_NILAI
# - TANYA_MATKUL_GAGAL   
# - FREE_CHAT

def info_nilai_terdeteksi(text):
    """Fungsi helper jaring pengaman untuk mendeteksi karakter nilai (A/B/C/D) dalam input manual"""
    pattern = r'\b[a-dA-D][+-]?\b|lulus|nilai'
    return bool(re.search(pattern, text))