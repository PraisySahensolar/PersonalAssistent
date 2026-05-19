# ai_service.py
# ======================================================================
# ARCHITECTURE PATTERN: FACADE LAYER (GATEWAY AGGREGATOR)
# File ini berada di Root Directory dan bertindak sebagai gerbang tunggal
# untuk mendistribusikan sub-service dari folder 'services/' 
# agar file handler UI tidak perlu merubah struktur import bawaannya.
# ======================================================================

# 🛠️ AGREGASI DATA DATABASE ( public.mahasiswa & public.system_logs )
from services.db_service import (
    catat_system_log,
    simpan_mahasiswa,
    cari_mahasiswa,
    reset_mahasiswa_db,
    supabase
)

# 🛠️ AGREGASI DATA CORE COGNITIVE LLM ( Google Gemini 2.5 Flash )
from services.gemini_service import (
    get_ai_response,
    get_ai_response_from_image,
    get_ai_response_from_pdf,
    ambil_data_kurikulum,
    KURIKULUM_CACHE
)

# 🛠️ AGREGASI DATA DETEKSI MATEMATIKA PARSING ( Python Engine )
from services.calc_service import (
    ekstraksi_sks_dari_rekomendasi,
    ekstraksi_ipk_sks,
    gabungkan_draf_nilai
)

# Re-exporting secara bersih untuk seluruh sub-module handlers/
__all__ = [
    'get_ai_response',
    'get_ai_response_from_image',
    'get_ai_response_from_pdf',
    'simpan_mahasiswa',
    'cari_mahasiswa',
    'reset_mahasiswa_db',
    'catat_system_log',
    'ekstraksi_ipk_sks',
    'ekstraksi_sks_dari_rekomendasi',
    'gabungkan_draf_nilai'
]