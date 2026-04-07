import pandas as pd
import httpx
import os
from datetime import datetime

# === إعدادات Supabase ===
URL = "https://allgrykxkfmtqyqqfixf.supabase.co"
KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImFsbGdyeWt4a2ZtdHF5cXFmaXhmIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzUzOTU1NjIsImV4cCI6MjA5MDk3MTU2Mn0.ztchcOgjIvUH8kmdLVqX0c6_9g5DPK0bzkBJSJPusCs"

headers = {
    "apikey": KEY,
    "Authorization": f"Bearer {KEY}",
    "Content-Type": "application/json",
    "Prefer": "resolution=merge-duplicates"
}

def get_data(table_name):
    endpoint = f"{URL}/rest/v1/{table_name}"
    with httpx.Client() as client:
        response = client.get(endpoint, headers=headers)
        if response.status_code == 200:
            return pd.DataFrame(response.json())
        return pd.DataFrame()

print("🚀 Starting Silver Layer Transformation...")

# سحب البيانات من جدول التحركات الأصلي
movements = get_data('inventory_movements')

if not movements.empty:
    print(f"✅ Data loaded. Processing {len(movements)} rows...")
    
    # 1. حساب صافي التغير (Net Change)
    if 'inventory_level_after' in movements.columns and 'inventory_level_before' in movements.columns:
        movements['net_change'] = movements['inventory_level_after'] - movements['inventory_level_before']
    else:
        movements['net_change'] = 0

    # 2. تحديد لو جاي من المخزن الرئيسي
    if 'from_location' in movements.columns:
        movements['is_from_central'] = movements['from_location'].str.contains('Central', case=False).fillna(False).astype(int)
    else:
        movements['is_from_central'] = 0

    # 3. حساب Risk Score افتراضي (بما إن الأعمدة الأصلية مش موجودة)
    # هنفترض إن لو الكمية كبيرة جداً (أكتر من 500 مثلاً) الـ Risk بيزيد
    if 'quantity_moved' in movements.columns:
        movements['risk_score'] = movements['quantity_moved'].apply(lambda x: 1.0 if x > 500 else 0.0)
    else:
        movements['risk_score'] = 0.0

    # اختيار الأعمدة اللي هنرفعها لجدول الـ Silver بس
    keep_cols = ['movement_id', 'item_id', 'movement_datetime', 'from_location', 
                 'to_location', 'quantity_moved', 'movement_type', 
                 'inventory_level_before', 'inventory_level_after', 
                 'net_change', 'is_from_central', 'risk_score']
    
    # التأكد إننا بناخد بس الأعمدة اللي موجودة فعلاً
    final_df = movements[[c for c in keep_cols if c in movements.columns]]

    # 4. الرفع لجدول silver_movements
    print("📤 Uploading to silver_movements...")
    endpoint_save = f"{URL}/rest/v1/silver_movements"
    data = final_df.to_dict('records')
    
    with httpx.Client(timeout=60.0) as client:
        res = client.post(endpoint_save, json=data, headers=headers)
        if res.status_code in [200, 201, 204]:
            print("✨ SUCCESS: Silver Layer is ready in Supabase!")
        else:
            print(f"❌ DATABASE ERROR: {res.text}")
else:
    print("❌ No data found to process.")