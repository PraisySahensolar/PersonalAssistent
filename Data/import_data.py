import os
import re
import pandas as pd
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()
supabase: Client = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))

def import_excel_smart(nama_file, nama_sheet, prodi_id):
    print(f"\n⏳ Menganalisis Sheet '{nama_sheet}'...")
    try:
        raw_df = pd.read_excel(nama_file, sheet_name=nama_sheet)
        
        # Cari baris header (Mencari kata 'Kode' atau 'kode MK')
        header_row_index = None
        for i, row in raw_df.iterrows():
            row_values = [str(val).strip().lower() for val in row.values]
            if 'kode' in row_values or 'code' in row_values or 'kode mk' in row_values:
                header_row_index = i + 1
                break
        
        if header_row_index is None:
            print(f"❌ Gagal menemukan header kolom di sheet {nama_sheet}")
            return

        df = pd.read_excel(nama_file, sheet_name=nama_sheet, skiprows=header_row_index)
        
        # Jika kolom terbaca angka, paksa ambil dari baris header tadi
        if isinstance(df.columns[0], int):
            df.columns = raw_df.iloc[header_row_index-1]
            
        df.columns = [str(c).strip() for c in df.columns]
        
        berhasil = 0
        for _, row in df.iterrows():
            # Coba ambil Kode (bisa 'Kode', 'Code', atau 'kode MK')
            kode = str(row.get('Kode', row.get('Code', row.get('kode MK', '')))).strip()
            # Coba ambil Nama (bisa 'Nama', 'Name', atau 'mata kuliah')
            nama = str(row.get('Nama', row.get('Name', row.get('mata kuliah', '')))).strip()
            
            if not kode or kode == 'nan' or len(kode) < 3 or nama == 'nan': continue
            
            # Ambil SKS (bisa 'SKS', 'sks', 'Credit(s)', atau 'kredit')
            sks_val = row.get('SKS', row.get('sks', row.get('Credit(s)', row.get('kredit', 0))))
            try: sks = int(float(sks_val))
            except: sks = 0
            
            tipe = str(row.get('Tipe', row.get('Type', ''))).lower()
            is_elective = 'elective' in tipe or 'pilihan' in tipe
            
            # Saring Prasyarat (bisa 'Pra-Syarat', 'Prerequisite', atau 'pre-requisite')
            pre_raw = str(row.get('Pra-Syarat', row.get('Prerequisite', row.get('pre-requisite', ''))))
            kodes = re.findall(r'[A-Z]{2,4}\s?\d{3,4}', pre_raw)
            prasyarat_clean = ", ".join([k.replace(" ", "") for k in kodes])
            
            data_insert = {
                "prodi_id": prodi_id,
                "kode_matkul": kode,
                "nama_matkul": nama,
                "sks": sks,
                "is_elective": is_elective,
                "prasyarat": prasyarat_clean # Pastikan nama kolom di Supabase sama!
            }
            
            try:
                supabase.table("kurikulum").insert(data_insert).execute()
                berhasil += 1
                print(f"  [+] {kode} - {nama}")
            except Exception as e_db:
                print(f"  [!] Gagal simpan {kode}: {e_db}")
            
        print(f"✅ Berhasil import {berhasil} matkul untuk Prodi ID {prodi_id}.")
        
    except Exception as e:
        print(f"❌ Error Sistem: {e}")

if __name__ == "__main__":
    file_name = 'Kurikulum FILKOM ALL PRODI.xlsx'
    import_excel_smart(file_name, 'INFORMATIKA', 1)
    import_excel_smart(file_name, 'SISTEM INFORMASI 2020', 2)
    import_excel_smart(file_name, 'TEKNOLOGI INFORMASI', 3)