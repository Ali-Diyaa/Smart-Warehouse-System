import os
from pathlib import Path
from typing import List, Dict, Any, Optional
from langchain_community.document_loaders import TextLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
import json

SAFETY_MANUAL_PATH = Path(__file__).parent.parent.parent / "data" / "safety_manual.txt"
CHROMA_DB_PATH = Path(__file__).parent.parent.parent / "data" / "chroma_db"

class RAGTool:
    def __init__(self, persist_directory: str = str(CHROMA_DB_PATH)):
        self.persist_directory = persist_directory
        self.embeddings = None
        self.vectorstore = None
        self._initialize()
    
    def _initialize(self):
        self.embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            model_kwargs={'device': 'cpu'}
        )
        self._load_or_create_vectorstore()
    
    def _load_or_create_vectorstore(self):
        if os.path.exists(self.persist_directory) and os.listdir(self.persist_directory):
            self.vectorstore = Chroma(
                persist_directory=self.persist_directory,
                embedding_function=self.embeddings
            )
        else:
            self._create_vectorstore()
    
    def _create_vectorstore(self):
        documents = []
        
        if SAFETY_MANUAL_PATH.exists():
            loader = TextLoader(str(SAFETY_MANUAL_PATH), encoding='utf-8')
            docs = loader.load()
            for doc in docs:
                doc.metadata = {"source": "safety_manual"}
            documents.extend(docs)
        
        from app.tools.supabase_client import supabase_client
        if supabase_client.is_connected():
            supabase_docs = self._fetch_supabase_documents()
            documents.extend(supabase_docs)
        
        if documents:
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=500,
                chunk_overlap=50,
                length_function=len
            )
            chunks = text_splitter.split_documents(documents)
            
            os.makedirs(self.persist_directory, exist_ok=True)
            self.vectorstore = Chroma.from_documents(
                documents=chunks,
                embedding=self.embeddings,
                persist_directory=self.persist_directory
            )
            self.vectorstore.persist()
    
    def _fetch_supabase_documents(self) -> List[Document]:
        from app.tools.supabase_client import supabase_client
        
        documents = []
        
        data = supabase_client.get_all_rag_data()
        
        dim_products = data.get("dim_product", [])
        for product in dim_products:
            text = self._format_product_doc(product)
            if text:
                documents.append(Document(
                    page_content=text,
                    metadata={"source": "dim_product", "product_id": product.get("id")}
                ))
        
        cv_box_ocr = data.get("cv_box_ocr", [])
        for ocr in cv_box_ocr:
            text = self._format_ocr_doc(ocr)
            if text:
                documents.append(Document(
                    page_content=text,
                    metadata={"source": "cv_box_ocr", "id": ocr.get("id")}
                ))
        
        cv_safety = data.get("cv_safety", [])
        for safety in cv_safety:
            text = self._format_safety_doc(safety)
            if text:
                documents.append(Document(
                    page_content=text,
                    metadata={"source": "cv_safety", "id": safety.get("id")}
                ))
        
        warehouse_dashboard = data.get("warehouse_dashboard", [])
        for dashboard in warehouse_dashboard:
            text = self._format_dashboard_doc(dashboard)
            if text:
                documents.append(Document(
                    page_content=text,
                    metadata={"source": "warehouse_dashboard", "id": dashboard.get("id")}
                ))
        
        boxes_alert = data.get("boxes_alert", [])
        for alert in boxes_alert:
            text = self._format_alert_doc(alert)
            if text:
                documents.append(Document(
                    page_content=text,
                    metadata={"source": "boxes_alert", "id": alert.get("id")}
                ))
        
        return documents
    
    def _format_product_doc(self, product: Dict) -> str:
        if not product:
            return ""
        
        parts = []
        
        name = product.get("item_name") or product.get("product_name") or product.get("name", "")
        if name:
            parts.append(f"المنتج: {name}")
        
        item_id = product.get("item_id", "")
        if item_id:
            parts.append(f"الرقم: {item_id}")
        
        category = product.get("category", "")
        if category:
            parts.append(f"التصنيف: {category}")
        
        stock_level = product.get("stock_level")
        if stock_level is not None:
            parts.append(f"المخزون: {stock_level}")
        
        unit_price = product.get("unit_price")
        if unit_price is not None:
            parts.append(f"السعر: ${unit_price}")
        
        return " | ".join(parts) if parts else ""
    
    def _format_ocr_doc(self, ocr: Dict) -> str:
        if not ocr:
            return ""
        
        parts = []
        
        filename = ocr.get("image_filename", "")
        if filename:
            parts.append(f"صورة: {filename}")
        
        pharma = ocr.get("pharma", 0)
        apparel = ocr.get("apparel", 0)
        groceries = ocr.get("groceries", 0)
        fragile = ocr.get("fragile", 0)
        total = ocr.get("total_boxes", 0)
        
        parts.append(f"صناديق: pharma={pharma}, apparel={apparel}, groceries={groceries}, fragile={fragile}, total={total}")
        
        return " | ".join(parts) if parts else ""
    
    def _format_safety_doc(self, safety: Dict) -> str:
        if not safety:
            return ""
        
        parts = []
        
        status = safety.get("status", "")
        if status:
            parts.append(f"الحالة: {status}")
        
        persons_count = safety.get("persons_count")
        if persons_count is not None:
            parts.append(f"عدد الأشخاص: {persons_count}")
        
        helmets_count = safety.get("helmets_count")
        if helmets_count is not None:
            parts.append(f"الخوذات: {helmets_count}")
        
        violations_count = safety.get("violations_count")
        if violations_count is not None:
            parts.append(f"عدد المخالفات: {violations_count}")
        
        timestamp = safety.get("timestamp", "")
        if timestamp:
            parts.append(f"التاريخ: {timestamp}")
        
        return " | ".join(parts) if parts else ""
    
    def _format_dashboard_doc(self, dashboard: Dict) -> str:
        if not dashboard:
            return ""
        
        parts = []
        
        item_name = dashboard.get("item_name", "")
        if item_name:
            parts.append(f"المنتج: {item_name}")
        
        item_id = dashboard.get("item_id", "")
        if item_id:
            parts.append(f"الرقم: {item_id}")
        
        category = dashboard.get("category", "")
        if category:
            parts.append(f"التصنيف: {category}")
        
        stock_level = dashboard.get("stock_level")
        if stock_level is not None:
            parts.append(f"المخزون: {stock_level}")
        
        reorder_point = dashboard.get("reorder_point")
        if reorder_point is not None:
            parts.append(f"نقطة إعادة الطلب: {reorder_point}")
        
        movement_type = dashboard.get("movement_type", "")
        if movement_type:
            parts.append(f"نوع الحركة: {movement_type}")
        
        return " | ".join(parts) if parts else ""
    
    def _format_alert_doc(self, alert: Dict) -> str:
        if not alert:
            return ""
        
        parts = []
        
        alert_id = alert.get("alert_id", "")
        if alert_id:
            parts.append(f"رقم التنبيه: {alert_id}")
        
        video_name = alert.get("video_name", "")
        if video_name:
            parts.append(f"الفيديو: {video_name}")
        
        alert_count = alert.get("alert_count")
        if alert_count is not None:
            parts.append(f"عدد التنبيهات: {alert_count}")
        
        detected_at = alert.get("detected_at", "")
        if detected_at:
            parts.append(f"التاريخ: {detected_at}")
        
        return " | ".join(parts) if parts else ""
    
    def refresh_vectorstore(self):
        import shutil
        if os.path.exists(self.persist_directory):
            shutil.rmtree(self.persist_directory)
        self.vectorstore = None
        self._initialize()
    
    def similarity_search(self, query: str, k: int = 4) -> List[str]:
        if not self.vectorstore:
            return []
        
        results = self.vectorstore.similarity_search(query, k=k)
        return [doc.page_content for doc in results]
    
    def get_relevant_info(self, query: str) -> str:
        results = self.similarity_search(query, k=3)
        if results:
            return "\n\n".join(results)
        return "No relevant information found."
    
    def search_storage_compatibility(self, product1: str, product2: str) -> Dict[str, Any]:
        from app.tools.inventory_tool import inventory_tool
        
        product1_info = inventory_tool.get_ingredients(product1)
        product2_info = inventory_tool.get_ingredients(product2)
        
        if not product1_info or not product2_info:
            return {
                "compatible": None,
                "reason": "One or both products not found in database",
                "product1": product1,
                "product2": product2
            }
        
        incompatible_1 = product1_info.get("incompatible_with", "").lower()
        incompatible_2 = product2_info.get("incompatible_with", "").lower()
        
        product2_category = product2_info.get("product_name", "").lower()
        product1_category = product1_info.get("product_name", "").lower()
        
        if product2_category in incompatible_1 or product1_category in incompatible_2:
            compatible = False
            reason = f"STORAGE INCOMPATIBLE: {product1_info['product_name']} is incompatible with {product2_info['product_name']}"
        else:
            compatible = True
            reason = f"STORAGE COMPATIBLE: {product1_info['product_name']} can be stored near {product2_info['product_name']}"
        
        return {
            "compatible": compatible,
            "reason": reason,
            "product1": {
                "name": product1_info["product_name"],
                "storage": product1_info["storage_requirements"],
                "incompatible_with": product1_info["incompatible_with"]
            },
            "product2": {
                "name": product2_info["product_name"],
                "storage": product2_info["storage_requirements"],
                "incompatible_with": product2_info["incompatible_with"]
            }
        }
    
    def get_storage_guidelines(self, product_name: str) -> Optional[Dict[str, Any]]:
        from app.tools.inventory_tool import inventory_tool
        
        product_info = inventory_tool.get_ingredients(product_name)
        if product_info:
            rag_info = self.get_relevant_info(f"storage requirements for {product_name}")
            return {
                "product_name": product_info["product_name"],
                "category": product_info["category"],
                "ingredients": product_info["ingredients"],
                "storage_requirements": product_info["storage_requirements"],
                "compatible_with": product_info["compatible_with"],
                "incompatible_with": product_info["incompatible_with"],
                "additional_guidelines": rag_info
            }
        return None

rag_tool = RAGTool()

def get_rag_tool_schemas() -> List[Dict[str, Any]]:
    return [
        {
            "name": "search_safety_manual",
            "description": "Search warehouse data including safety reports, product info, OCR results, and dashboard metrics",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query about safety, storage, products, or warehouse metrics"}
                },
                "required": ["query"]
            }
        },
        {
            "name": "check_storage_compatibility",
            "description": "Check if two products can be stored together based on ingredients and storage requirements",
            "parameters": {
                "type": "object",
                "properties": {
                    "product1": {"type": "string", "description": "First product name"},
                    "product2": {"type": "string", "description": "Second product name"}
                },
                "required": ["product1", "product2"]
            }
        },
        {
            "name": "get_product_storage_guidelines",
            "description": "Get detailed storage guidelines for a specific product including ingredients and compatibility",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_name": {"type": "string", "description": "Product name to get guidelines for"}
                },
                "required": ["product_name"]
            }
        }
    ]

RAG_TOOL_FUNCTIONS = {
    "search_safety_manual": lambda query: rag_tool.get_relevant_info(query),
    "check_storage_compatibility": lambda product1, product2: rag_tool.search_storage_compatibility(product1, product2),
    "get_product_storage_guidelines": lambda product_name: rag_tool.get_storage_guidelines(product_name),
}
