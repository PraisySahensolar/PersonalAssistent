# services/calc_service.py
import re
from services.gemini_service import KURIKULUM_CACHE

def ekstraksi_sks_dari_rekomendasi(teks_jawaban_ai):
    """Fungsi helper analitik untuk mendeteksi total angka rekomendasi beban kontrak SKS dari teks keluaran Pray"""
    match = re.search(r'(?:TOTAL|Total)\s*SKS:\s*(\d+)', teks_jawaban_ai)
    return int(match.group(1)) if match else 0

def ekstraksi_ipk_sks(teks: str):
    """ENGINE ANALITIK MATEMATIKA PARSING PYTHON MURNI (Dual-IPK Calculator)"""
    print("\n🧮 [ENGINE START]: Memulai perhitungan matematis dual-IPK menggunakan Python Engine...")
    
    konversi_bobot = {
        'A': 4.0, 'A-': 3.7, 'B+': 3.3, 'B': 3.0, 'B-': 2.7,
        'C+': 2.3, 'C': 2.0, 'C-': 1.7, 'D': 1.0, 'F': 0.0, 'E': 0.0
    }
    
    total_points_general = total_sks_general = total_points_major = total_sks_major = total_sks_lulus = 0
    baris_matkul = re.findall(r'\[([A-Z0-9]+)\].*?\|\s*([A-F][+-]?)\s*\|\s*([A-Za-z\s]+)', teks)
    
    print(f"📋 [ENGINE PROCESSING]: Mendeteksi {len(baris_matkul)} baris mata kuliah terekstraksi.")
    
    for kode, nilai, kategori in baris_matkul:
        kode, nilai, kategori = kode.strip().upper(), nilai.strip().upper(), kategori.strip().lower()
        sks = 3 
        
        for prodi_id in KURIKULUM_CACHE:
            if kode in KURIKULUM_CACHE[prodi_id]:
                sks_match = re.search(rf'\[{kode}\].*?\|\s*(\d+)\s*SKS', KURIKULUM_CACHE[prodi_id])
                if sks_match: sks = int(sks_match.group(1))
                break
                
        if any(keyword in kode for keyword in ["FILG", "EDU", "WEDU", "MATH000"]):
            if "IS1221" not in kode: sks = 2 if "WEDU" not in kode else 1

        bobot = konversi_bobot.get(nilai, 0.0)
        print(f"  🔹 [PARSING LOG] Matkul: {kode} | Nilai Huruf: {nilai} (Bobot: {bobot}) | SKS: {sks} | Kategori: {kategori.upper()}")

        # IPK GENERAL
        total_sks_general += sks
        total_points_general += (bobot * sks)
        if bobot >= 2.0: total_sks_lulus += sks

        # IPK MAJOR
        if kategori in ['major', 'basic']:
            total_sks_major += sks
            total_points_major += (bobot * sks)

    ipk_general = round(total_points_general / total_sks_general, 2) if total_sks_general > 0 else 0.0
    ipk_major = round(total_points_major / total_sks_major, 2) if total_sks_major > 0 else 0.0
    
    print(f"🏁 [ENGINE LOG COMPLETE]: IPK Gen: {ipk_general} | IPK Major: {ipk_major} | SKS Lulus: {total_sks_lulus}")
    return ipk_general, ipk_major, total_sks_lulus

def gabungkan_draf_nilai(draf_lama: str, draf_baru: str) -> str:
    """
    Menggabungkan draf nilai lama dari database dengan draf nilai baru dari OCR/Manual.
    Jika terdapat kode mata kuliah yang sama, nilai versi terbaru yang akan digunakan (Retake Handler).
    """
    if not draf_lama or "DRAF" not in draf_lama: 
        return draf_baru
    if not draf_baru: 
        return draf_lama

    map_matkul = {}
    pattern_kode = r'\[([A-Z0-9]+)\]'

    # 1. Ekstrak dan masukkan data lama ke dalam kamus map
    for line in draf_lama.strip().split("\n"):
        match = re.search(pattern_kode, line)
        if match:
            kode = match.group(1)
            map_matkul[kode] = line.strip()

    # 2. Ekstrak data baru (Jika kode sama, otomatis memperbarui nilai lama)
    for line in draf_baru.strip().split("\n"):
        match = re.search(pattern_kode, line)
        if match:
            kode = match.group(1)
            map_matkul[kode] = line.strip()

    # 3. Susun kembali string draf kumulatif sesuai format standar sistem Pray
    teks_gabungan = "DRAF HASIL PEMBACAAN DOKUMEN:\n"
    for kode, line in map_matkul.items():
        line_clean = line.replace("DRAF HASIL PEMBACAAN DOKUMEN:", "").replace("- ", "").strip()
        if "Mohon periksa" in line_clean or "━━━━" in line_clean or not line_clean:
            continue
        teks_gabungan += f"- {line_clean}\n"

    teks_gabungan += "━━━━━━━━━━━━━━━━━━━━━━━━\nMohon periksa draf di atas. Apakah Pray membaca nilai Anda dengan benar?"
    return teks_gabungan