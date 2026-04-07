
import pandas as pd
import httpx
import os
from datetime import datetime
import time

# === إعدادات Supabase ===
URL = "https://allgrykxkfmtqyqqfixf.supabase.co"
KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImFsbGdyeWt4a2ZtdHF5cXFmaXhmIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzUzOTU1NjIsImV4cCI6MjA5MDk3MTU2Mn0.ztchcOgjIvUH8kmdLVqX0c6_9g5DPK0bzkBJSJPusCs"

headers = {
    "apikey": KEY,
    "Authorization": f"Bearer {KEY}",
    "Content-Type": "application/json",
    "Prefer": "resolution=merge-duplicates"
}

def get_table_columns(table_name):
    """بيسأل سوبابيز إيه الأعمدة اللي مسموح نرفع فيها"""
    try:
        endpoint = f"{URL}/rest/v1/{table_name}?limit=1"
        with httpx.Client() as client:
            res = client.get(endpoint, headers=headers)
            if res.status_code == 200 and len(res.json()) > 0:
                return list(res.json()[0].keys())
        return None
    except:
        return None

def upload_in_chunks(table_name, df, chunk_size=100):
    endpoint = f"{URL}/rest/v1/{table_name}"
    
    # 1. تنظيف البيانات من الـ NaN (الخانات الفاضية)
    df = df.fillna(0) # بيستبدل أي خانة فاضية بـ 0
    
    # 2. مطابقة الأعمدة مع الداتابيز
    db_cols = get_table_columns(table_name)
    if db_cols:
        # بناخد بس الأعمدة اللي موجودة في الاتنين (الـ CSV والداتابيز)
        final_cols = [c for c in df.columns if c in db_cols]
        df = df[final_cols]
        print(f"  🎯 Matching columns for {table_name}: {final_cols}")

    data = df.to_dict('records')
    
    with httpx.Client(timeout=60.0) as client:
        for i in range(0, len(data), chunk_size):
            chunk = data[i:i + chunk_size]
            try:
                response = client.post(endpoint, json=chunk, headers=headers)
                if response.status_code in [200, 201, 204]:
                    print(f"  ✅ Chunk {i//chunk_size + 1} uploaded")
                else:
                    print(f"  ❌ Error: {response.text}")
            except Exception as e:
                print(f"  ⚠️ Error: {e}")
                time.sleep(1)

print("🚀 Starting Auto-Fix Data Loading...")

files_to_load = {
    'items': 'data/raw/main_dataset.csv',
    'inventory_movements': 'data/raw/movements_dataset.csv',
    'cv_attendance': 'data/raw/cv_attendance.csv',
    'cv_safety': 'data/raw/safety.csv',
    'cv_box_ocr': 'data/raw/ocr_results.csv'
}

for table_name, file_path in files_to_load.items():
    if os.path.exists(file_path):
        print(f"📦 Processing {table_name}...")
        df = pd.read_csv(file_path)
        # مسح الأعمدة الغريبة اللي بتبدأ بـ Unnamed (بتاعة الإكسيل)
        df = df.loc[:, ~df.columns.str.contains('^Unnamed')]
        
        upload_in_chunks(table_name, df)
    else:
        print(f"⚠️ File not found: {file_path}")

print("🏁 Finished!")