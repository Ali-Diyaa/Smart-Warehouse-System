import pandas as pd
from sqlalchemy import create_engine
import urllib.parse
import traceback
from pathlib import Path

print("🚀 CV Data Uploader - النسخة النهائية\n")

# ==================== Connection ====================
raw_password = "%*g.i/+D4cjE7Q8"
safe_password = urllib.parse.quote_plus(raw_password)

CONNECTION_STRING = (
    f"postgresql://postgres.allgrykxkfmtqyqqfixf:{safe_password}@"
    "aws-1-eu-central-2.pooler.supabase.com:6543/postgres"
)

engine = create_engine(
    CONNECTION_STRING,
    pool_pre_ping=True,
    connect_args={"sslmode": "require"}
)

def upload_cv_data(df: pd.DataFrame, table_name: str, chunksize: int = 1000):
    try:
        df = df.copy()

        # ====================== تنظيف الأعمدة ======================
        rename_map = {
            'emp_name': 'person_name',
            'name': 'person_name',
            'timestamps': 'timestamp',
            'timestamp': 'timestamp',
            'filename': 'image_filename',
            'image': 'image_filename',
        }
        df = df.rename(columns=rename_map)

        # حذف أعمدة Unnamed
        df = df.loc[:, ~df.columns.str.contains('^Unnamed', na=False)]

        # ====================== معالجة خاصة لـ cv_safety ======================
        if table_name == "cv_safety":
            # لو فيه عمودين date و time → ندمجهم
            if 'date' in df.columns and 'time' in df.columns:
                # تحويل date و time لنص ثم دمجهم
                df['timestamp'] = pd.to_datetime(
                    df['date'].astype(str) + ' ' + df['time'].astype(str), 
                    errors='coerce'
                )
                df = df.drop(columns=['date', 'time'], errors='ignore')
            elif 'timestamp' not in df.columns and 'time' in df.columns:
                df['timestamp'] = pd.to_datetime(df['time'], errors='coerce')
                df = df.drop(columns=['time'], errors='ignore')

        # تحويل timestamp للجداول اللي فيها
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')

        # رفع البيانات
        df.to_sql(
            table_name,
            engine,
            if_exists='replace',
            index=False,
            method='multi',
            chunksize=chunksize
        )
        print(f"✅ تم رفع {len(df):,} سجل بنجاح → {table_name}")
        return True
        
    except Exception as e:
        print(f"❌ فشل رفع {table_name}: {str(e)}")
        traceback.print_exc()
        return False


# ====================== الرفع ======================
if __name__ == "__main__":
    base_folder = Path(r"C:\Users\MSI\Desktop\Warehouse_Project")
    
    upload_list = [
        {"file": "cv_attendance",            "table": "cv_attendance"},
        {"file": "safety.csv",               "table": "cv_safety"},
        {"file": "product_detection_output", "table": "cv_product_detection"},
        {"file": "ocr_results",              "table": "cv_box_ocr"},
    ]

    success_count = 0
    for item in upload_list:
        file_path = base_folder / item["file"]
        if not file_path.exists():
            file_path = base_folder / f"{item['file']}.csv"

        if not file_path.exists():
            print(f"⚠️ الملف مش موجود: {item['file']}")
            continue

        try:
            print(f"⏳ جاري قراءة: {file_path.name} ...")
            df = pd.read_csv(file_path)
            print(f"   → عدد السطور: {len(df):,}")
            
            upload_cv_data(df, item["table"])
            success_count += 1

        except Exception as e:
            print(f"❌ خطأ في معالجة {file_path.name}: {str(e)}")

    print(f"\n🎉 انتهى! نجح رفع {success_count} من {len(upload_list)} جدول.")