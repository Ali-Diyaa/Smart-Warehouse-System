import pandas as pd
from datetime import datetime
import os

# Create folders if not exist
os.makedirs('data/bronze', exist_ok=True)
os.makedirs('data/silver', exist_ok=True)
os.makedirs('data/gold', exist_ok=True)

print("Starting Ingestion...")

# Load all raw files
files = {
    'main': 'data/raw/main_dataset.csv',
    'movements': 'data/raw/movements_dataset.csv',
    'cv_detection': 'data/raw/product_detection_output.csv',
    'cv_attendance': 'data/raw/cv_attendance.csv',
    'safety': 'data/raw/safety.csv',
    'ocr': 'data/raw/ocr_results.csv'
}

# Read and save to bronze
for name, path in files.items():
    try:
        df = pd.read_csv(path)
        df['ingestion_date'] = datetime.now()
        df['source'] = name
        df.to_csv(f'data/bronze/{name}.csv', index=False)
        print(f"✓ {name} loaded and saved to bronze")
    except Exception as e:
        print(f"✗ Error loading {name}: {e}")

print("Ingestion Completed!")