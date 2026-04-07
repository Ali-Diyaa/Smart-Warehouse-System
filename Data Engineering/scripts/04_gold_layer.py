import pandas as pd
import httpx
from datetime import datetime

# === 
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
        return pd.DataFrame(response.json()) if response.status_code == 200 else pd.DataFrame()

print("🚀 Creating Gold Layer - Star Schema...")

# جلب البيانات النظيفة من الـ Silver والـ Items الأصلية
items = get_data('items')
silver_movements = get_data('silver_movements')

if not items.empty and not silver_movements.empty:
    
    # 1. Dimension Table: dim_product
    # بنختار الأعمدة الوصفية للمنتج فقط
    product_cols = ['item_id', 'item_name', 'category', 'stock_level', 'unit_price', 'inventory_value']
    dim_product = items[[c for c in product_cols if c in items.columns]].copy()
    dim_product['ingestion_date'] = datetime.now().isoformat()
    
    # 2. Fact Table: fact_movements
    # بنختار الأعمدة اللي فيها "أرقام" وتحركات فعلية
    fact_cols = ['movement_id', 'item_id', 'movement_datetime', 'from_location', 
                 'to_location', 'quantity_moved', 'movement_type', 'net_change', 
                 'risk_score', 'inventory_level_before', 'inventory_level_after']
    fact_movements = silver_movements[[c for c in fact_cols if c in silver_movements.columns]].copy()

    # دالة الرفع
    def upload_gold(table_name, df):
        endpoint = f"{URL}/rest/v1/{table_name}"
        data = df.to_dict('records')
        with httpx.Client(timeout=60.0) as client:
            res = client.post(endpoint, json=data, headers=headers)
            if res.status_code in [200, 201, 204]:
                print(f"✅ Gold Table '{table_name}' is ready!")
            else:
                print(f"❌ Error in {table_name}: {res.text}")

    upload_gold('dim_product', dim_product)
    upload_gold('fact_movements', fact_movements)

else:
    print("⚠️ Missing Silver or Items data to create Gold Layer.")

print("🏁 Gold Layer (Star Schema) Created Successfully!")