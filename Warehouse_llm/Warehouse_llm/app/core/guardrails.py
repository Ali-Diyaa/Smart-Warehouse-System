from enum import Enum
from typing import Dict, List, Optional
import re

class IntentCategory(str, Enum):
    INVENTORY_QUERY = "inventory_query"
    STORAGE_SAFETY = "storage_safety"
    EXPIRY_ALERT = "expiry_alert"
    REORDER_PREDICTION = "reorder_prediction"
    STOCKTAKING = "stocktaking"
    SAFETY_COMPLIANCE = "safety_complance"
    GENERAL_WAREHOUSE = "general_warehouse"
    OUT_OF_SCOPE = "out_of_scope"

class Role(str, Enum):
    ADMIN = "admin"
    WORKER = "worker"
    GUEST = "guest"

OUT_OF_SCOPE_PATTERNS = [
    r"فوتبول|كرة قدم|football|soccer",
    r"سياسة|politics|انتخاب|انتخابات",
    r"طقس|weather",
    r"اخبار|news|أخبار",
    r"رياضة|sport|كرة سلة|basketball|tennis|golf",
    r"ترفيه|entertainment|film|movie|سينما",
    r"طقس|درجة الحرارة الخارجية",
    r"اغاني|music|أغنية",
    r"دين|religion|教堂|教会",
    r"طبخ|cooking|وصفات",
    r"طب|medical|دكتور| doctor",
]

# Only clear out-of-scope keywords that should ALWAYS be blocked
CLEAR_OUT_OF_SCOPE = [
    "فوتبول", "كرة قدم", "football", "soccer",
    "سياسة", "politics", "انتخاب",
    "طقس", "weather",
    "اخبار", "news",
    "ترفيه", "entertainment", "فيلم", "movie",
]

class Guardrails:
    def __init__(self):
        self.role_permissions: Dict[Role, Dict[str, bool]] = {
            Role.ADMIN: {
                "inventory_read": True,
                "inventory_write": True,
                "expiry_alerts": True,
                "reorder_prediction": True,
                "safety_compliance": True,
                "stocktaking": True,
                "system_config": True,
            },
            Role.WORKER: {
                "inventory_read": True,
                "inventory_write": False,
                "expiry_alerts": True,
                "reorder_prediction": False,
                "safety_compliance": True,
                "stocktaking": True,
                "system_config": False,
            },
            Role.GUEST: {
                "inventory_read": True,
                "inventory_write": False,
                "expiry_alerts": False,
                "reorder_prediction": False,
                "safety_compliance": False,
                "stocktaking": False,
                "system_config": False,
            },
        }
    
    def is_warehouse_related(self, message: str) -> bool:
        message_lower = message.lower()
        
        # Only block clearly out-of-scope topics
        for pattern in OUT_OF_SCOPE_PATTERNS:
            if re.search(pattern, message_lower):
                return False
        
        # Check for clear out-of-scope keywords
        for keyword in CLEAR_OUT_OF_SCOPE:
            if keyword.lower() in message_lower:
                return False
        
        # Allow everything else (default to warehouse-related)
        # Let the LLM handle the response if it's not relevant
        return True
    
    def classify_intent(self, message: str) -> IntentCategory:
        message_lower = message.lower()
        
        # Check for safety/compliance
        if any(k in message_lower for k in ["violation", "انتهاك", "helmet", "خوذة", "safety", "سلامة"]):
            return IntentCategory.SAFETY_COMPLIANCE
        
        # Check for expiry
        if any(k in message_lower for k in ["expiry", "انتهاء", "صلاحية", "تلف", "منتهي", "ينتهي"]):
            return IntentCategory.EXPIRY_ALERT
        
        # Check for reorder
        if any(k in message_lower for k in ["reorder", "restock", "نقص", "low stock", "منخفض"]):
            return IntentCategory.REORDER_PREDICTION
        
        # Check for storage compatibility
        if any(k in message_lower for k in ["توافق", "compatible", "بجانب", "قرب"]):
            return IntentCategory.STORAGE_SAFETY
        
        # Everything else is general warehouse (let LLM handle it)
        return IntentCategory.GENERAL_WAREHOUSE
    
    def get_role(self, role_str: str) -> Role:
        role_str_lower = role_str.lower().strip()
        for role in Role:
            if role.value == role_str_lower:
                return role
        return Role.GUEST
    
    def has_permission(self, role: Role, permission: str) -> bool:
        return self.role_permissions.get(role, {}).get(permission, False)
    
    def filter_tools_by_role(self, role: Role, tools: List[str]) -> List[str]:
        allowed_tools = []
        for tool in tools:
            if "get" in tool.lower() or "search" in tool.lower():
                if self.has_permission(role, "inventory_read"):
                    allowed_tools.append(tool)
            elif "update" in tool.lower() or "delete" in tool.lower() or "insert" in tool.lower():
                if self.has_permission(role, "inventory_write"):
                    allowed_tools.append(tool)
            elif "expiry" in tool.lower():
                if self.has_permission(role, "expiry_alerts"):
                    allowed_tools.append(tool)
            elif "reorder" in tool.lower():
                if self.has_permission(role, "reorder_prediction"):
                    allowed_tools.append(tool)
            elif "safety" in tool.lower() or "helmet" in tool.lower():
                if self.has_permission(role, "safety_compliance"):
                    allowed_tools.append(tool)
            elif "stocktaking" in tool.lower():
                if self.has_permission(role, "stocktaking"):
                    allowed_tools.append(tool)
            else:
                allowed_tools.append(tool)
        
        return allowed_tools
    
    def get_out_of_scope_response(self) -> str:
        return """عذراً، أنا مساعد ذكي متخصص في إدارة المستودعات فقط.

يمكنني مساعدتك في:
📦 الاستفسار عن المخزون والمنتجات
📅 تنبيهات الصلاحية والمنتجات قريبة الانتهاء
📊 توقعات إعادة الطلب
🔒 فحص توافق التخزين
⚠️ إرشادات السلامة والتخزين
📋 جرد المنتجات حسب الموقع أو التصنيف

كيف يمكنني مساعدتك في شيء متعلق بالمستودع؟"""
    
    def get_permission_denied_response(self, feature: str) -> str:
        return f"عذراً، ليس لديك صلاحية الوصول إلى ميزة: {feature}\n\nيرجى التواصل مع المدير للحصول على الصلاحيات اللازمة."

guardrails = Guardrails()
