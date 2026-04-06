import sqlite3
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path

DATABASE_PATH = Path(__file__).parent.parent.parent / "data" / "warehouse_db.sqlite"
DATABASE_PATH = DATABASE_PATH.resolve()

class InventoryTool:
    def __init__(self, db_path: str = str(DATABASE_PATH)):
        self.db_path = db_path
    
    def _get_connection(self):
        return sqlite3.connect(self.db_path)
    
    def get_all_products(self) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM inventory")
        rows = cursor.fetchall()
        conn.close()
        
        columns = ["id", "product_name", "brand", "quantity", "price", "location", "category", "expiry_date", "reorder_level"]
        return [dict(zip(columns, row)) for row in rows]
    
    def get_product_by_id(self, product_id: int) -> Optional[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM inventory WHERE id = ?", (product_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            columns = ["id", "product_name", "brand", "quantity", "price", "location", "category", "expiry_date", "reorder_level"]
            return dict(zip(columns, row))
        return None
    
    def get_products_by_category(self, category: str) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM inventory WHERE category = ?", (category,))
        rows = cursor.fetchall()
        conn.close()
        
        columns = ["id", "product_name", "brand", "quantity", "price", "location", "category", "expiry_date", "reorder_level"]
        return [dict(zip(columns, row)) for row in rows]
    
    def search_products(self, search_term: str) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM inventory WHERE product_name LIKE ? OR brand LIKE ? OR category LIKE ?",
            (f"%{search_term}%", f"%{search_term}%", f"%{search_term}%")
        )
        rows = cursor.fetchall()
        conn.close()
        
        columns = ["id", "product_name", "brand", "quantity", "price", "location", "category", "expiry_date", "reorder_level"]
        return [dict(zip(columns, row)) for row in rows]
    
    def get_low_stock_products(self) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM inventory WHERE quantity < reorder_level"
        )
        rows = cursor.fetchall()
        conn.close()
        
        columns = ["id", "product_name", "brand", "quantity", "price", "location", "category", "expiry_date", "reorder_level"]
        return [dict(zip(columns, row)) for row in rows]
    
    def get_expiring_products(self, months: int = 3) -> List[Dict[str, Any]]:
        cutoff_date = (datetime.now() + timedelta(days=months * 30)).strftime("%Y-%m-%d")
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM inventory WHERE expiry_date <= ? ORDER BY expiry_date ASC",
            (cutoff_date,)
        )
        rows = cursor.fetchall()
        conn.close()
        
        columns = ["id", "product_name", "brand", "quantity", "price", "location", "category", "expiry_date", "reorder_level"]
        return [dict(zip(columns, row)) for row in rows]
    
    def get_products_by_location(self, location: str) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM inventory WHERE location LIKE ?",
            (f"%{location}%",)
        )
        rows = cursor.fetchall()
        conn.close()
        
        columns = ["id", "product_name", "brand", "quantity", "price", "location", "category", "expiry_date", "reorder_level"]
        return [dict(zip(columns, row)) for row in rows]
    
    def get_inventory_summary(self) -> Dict[str, Any]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM inventory")
        total_products = cursor.fetchone()[0]
        
        cursor.execute("SELECT SUM(quantity) FROM inventory")
        total_quantity = cursor.fetchone()[0] or 0
        
        cursor.execute("SELECT SUM(quantity * price) FROM inventory")
        total_value = cursor.fetchone()[0] or 0.0
        
        cursor.execute("SELECT COUNT(*) FROM inventory WHERE quantity < reorder_level")
        low_stock_count = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            "total_products": total_products,
            "total_quantity": total_quantity,
            "total_value": round(total_value, 2),
            "low_stock_count": low_stock_count
        }
    
    def get_categories(self) -> List[str]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT category FROM inventory")
        categories = [row[0] for row in cursor.fetchall()]
        conn.close()
        return categories
    
    def get_ingredients(self, product_name: str) -> Optional[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM products_ingredients WHERE product_name LIKE ?",
            (f"%{product_name}%",)
        )
        row = cursor.fetchone()
        conn.close()
        
        if row:
            columns = ["id", "product_name", "category", "ingredients", "storage_requirements", "compatible_with", "incompatible_with"]
            return dict(zip(columns, row))
        return None
    
    def get_all_ingredients(self) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products_ingredients")
        rows = cursor.fetchall()
        conn.close()
        
        columns = ["id", "product_name", "category", "ingredients", "storage_requirements", "compatible_with", "incompatible_with"]
        return [dict(zip(columns, row)) for row in rows]

inventory_tool = InventoryTool()

def get_tool_schemas() -> List[Dict[str, Any]]:
    return [
        {
            "name": "get_all_products",
            "description": "Get all products from the inventory database",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        },
        {
            "name": "get_product_by_id",
            "description": "Get a specific product by its ID",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {"type": "integer", "description": "The product ID"}
                },
                "required": ["product_id"]
            }
        },
        {
            "name": "get_products_by_category",
            "description": "Get products filtered by category (e.g., Soaps, Makeup, Skincare, Haircare, Bath, Bodycare)",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "description": "Product category"}
                },
                "required": ["category"]
            }
        },
        {
            "name": "search_products",
            "description": "Search products by name, brand, or category",
            "parameters": {
                "type": "object",
                "properties": {
                    "search_term": {"type": "string", "description": "Search term"}
                },
                "required": ["search_term"]
            }
        },
        {
            "name": "get_low_stock_products",
            "description": "Get products where quantity is below reorder level (needs restocking)",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        },
        {
            "name": "get_expiring_products",
            "description": "Get products expiring within specified months (default 3 months)",
            "parameters": {
                "type": "object",
                "properties": {
                    "months": {"type": "integer", "description": "Number of months to check (default: 3)", "default": 3}
                },
                "required": []
            }
        },
        {
            "name": "get_products_by_location",
            "description": "Get products by storage location/aisle",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {"type": "string", "description": "Location or aisle (e.g., 'Aisle 1', 'Shelf A')"}
                },
                "required": ["location"]
            }
        },
        {
            "name": "get_inventory_summary",
            "description": "Get overall inventory statistics",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        },
        {
            "name": "get_ingredients",
            "description": "Get ingredients and compatibility info for a product (for storage decisions)",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_name": {"type": "string", "description": "Product name to search"}
                },
                "required": ["product_name"]
            }
        },
        {
            "name": "get_categories",
            "description": "Get list of all product categories",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    ]

TOOL_FUNCTIONS = {
    "get_all_products": lambda: inventory_tool.get_all_products(),
    "get_product_by_id": lambda product_id: inventory_tool.get_product_by_id(product_id),
    "get_products_by_category": lambda category: inventory_tool.get_products_by_category(category),
    "search_products": lambda search_term: inventory_tool.search_products(search_term),
    "get_low_stock_products": lambda: inventory_tool.get_low_stock_products(),
    "get_expiring_products": lambda months=3: inventory_tool.get_expiring_products(months),
    "get_products_by_location": lambda location: inventory_tool.get_products_by_location(location),
    "get_inventory_summary": lambda: inventory_tool.get_inventory_summary(),
    "get_ingredients": lambda product_name: inventory_tool.get_ingredients(product_name),
    "get_categories": lambda: inventory_tool.get_categories(),
}
