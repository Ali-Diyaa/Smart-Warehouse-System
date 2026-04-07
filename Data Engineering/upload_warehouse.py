import pandas as pd
from sqlalchemy import create_engine
import urllib.parse

raw_password = "%*g.i/+D4cjE7Q8"
safe_password = urllib.parse.quote_plus(raw_password)

CONNECTION_STRING = f"postgresql://postgres:{safe_password}@db.allgrykxkfmtqyqqfixf.supabase.co:5432/postgres"

engine = create_engine(CONNECTION_STRING)

def upload_cv_data(df, table_name):
    df.to_sql(table_name, engine, if_exists='append', index=False)
    print(f"✅ تم رفع {len(df)} سجل إلى {table_name}")