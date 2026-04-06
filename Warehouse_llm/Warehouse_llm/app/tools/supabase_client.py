import os
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

class SupabaseClient:
    def __init__(self):
        self.client: Optional[Client] = None
        if SUPABASE_URL and SUPABASE_KEY:
            self.client = create_client(SUPABASE_URL, SUPABASE_KEY)
    
    def is_connected(self) -> bool:
        return self.client is not None
    
    def fetch_table(self, table_name: str, limit: int = 1000) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        try:
            response = self.client.table(table_name).select("*").limit(limit).execute()
            return response.data if response.data else []
        except Exception as e:
            print(f"Error fetching {table_name}: {e}")
            return []
    
    def fetch_by_filter(self, table_name: str, filters: Dict[str, Any], limit: int = 100) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        try:
            query = self.client.table(table_name).select("*")
            for key, value in filters.items():
                query = query.eq(key, value)
            response = query.limit(limit).execute()
            return response.data if response.data else []
        except Exception as e:
            print(f"Error fetching {table_name} with filters: {e}")
            return []

    def get_dim_product(self) -> List[Dict[str, Any]]:
        return self.fetch_table("dim_product")
    
    def get_cv_box_ocr(self, limit: int = 500) -> List[Dict[str, Any]]:
        return self.fetch_table("cv_box_ocr", limit)
    
    def get_cv_safety(self, limit: int = 500) -> List[Dict[str, Any]]:
        return self.fetch_table("cv_safety", limit)
    
    def get_warehouse_dashboard(self, limit: int = 100) -> List[Dict[str, Any]]:
        return self.fetch_table("warehouse_dashboard", limit)
    
    def get_items(self, limit: int = 1000) -> List[Dict[str, Any]]:
        return self.fetch_table("items", limit)
    
    def get_boxes_alert(self, limit: int = 100) -> List[Dict[str, Any]]:
        return self.fetch_table("boxes_alert", limit)
    
    def get_vw_warehouse_dashboard(self, limit: int = 100) -> List[Dict[str, Any]]:
        return self.fetch_table("vw_warehouse_dashboard", limit)

    def get_all_rag_data(self) -> Dict[str, List[Dict[str, Any]]]:
        return {
            "dim_product": self.get_dim_product(),
            "cv_box_ocr": self.get_cv_box_ocr(),
            "cv_safety": self.get_cv_safety(),
            "warehouse_dashboard": self.get_warehouse_dashboard(),
            "items": self.get_items(),
            "boxes_alert": self.get_boxes_alert(),
            "vw_warehouse_dashboard": self.get_vw_warehouse_dashboard(),
        }

supabase_client = SupabaseClient()
