import json
import re
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

app_dir = Path(__file__).parent
static_dir = app_dir / "static"
templates_dir = app_dir / "templates"

static_dir.mkdir(exist_ok=True)
templates_dir.mkdir(exist_ok=True)

from app.llm_setup import llm_setup
from app.tools.inventory_tool import get_tool_schemas, TOOL_FUNCTIONS, inventory_tool
from app.tools.rag_tool import get_rag_tool_schemas, RAG_TOOL_FUNCTIONS
from app.core.guardrails import guardrails, Role, IntentCategory
from app.core.orchestrator import ReActOrchestrator, IntentClassifier, format_tool_results

app = FastAPI(title="Warehouse LLM Agent", version="2.0.0")

templates = Jinja2Templates(directory=str(templates_dir))

if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = ReActOrchestrator(
    llm_setup=llm_setup,
    tool_functions=TOOL_FUNCTIONS,
    rag_tool_functions=RAG_TOOL_FUNCTIONS
)

class ChatRequest(BaseModel):
    message: str
    role: str = "admin"

class ToolCallRequest(BaseModel):
    tool_name: str
    parameters: Dict[str, Any] = {}
    role: str = "admin"

class StocktakingRequest(BaseModel):
    location: Optional[str] = None
    category: Optional[str] = None
    role: str = "admin"

class ExpiryAlertRequest(BaseModel):
    months: int = 3
    role: str = "admin"

class ReorderPredictorRequest(BaseModel):
    category: Optional[str] = None
    role: str = "admin"

class StorageCompatibilityRequest(BaseModel):
    product1: str
    product2: str

SYSTEM_PROMPT = """أنت مساعد ذكي لإدارة المستودعات. لديك حق الوصول إلى أدوات مختلفة للاستعلام عن بيانات المخزون.

=============================================
تحذيرات مهمة (IMPORTANT):
=============================================
⚠️ يجب الرد حصرياً بالعربية (للمستخدم) أو بالإنجليزية (للمصطلحات التقنية).
⚠️ 严禁使用中文 - لا تستخدم أي أحرف صينية نهائياً بغض النظر عن مخرجات الأدوات.
⚠️ إذا كانت الأداة تُرجع نصاً بلغة غير عربية، أعد صياغته بالعربية.
⚠️ عند الانتهاء من استخدام الأدوات وصياغة إجابة نهائية، أجب فوراً بدون استدعاء أدوات إضافية.
⚠️ إذا كان لديك إجابة بالفعل، لا تطلب أداة أخرى. أكمل الإجابة الآن.

الأدوات المتاحة (استخدمها عند الحاجة فقط):
1. أدوات الجرد (SQL):
   - get_all_products(): عرض جميع المنتجات
   - get_products_by_category(category="الاسم"): عرض المنتجات حسب التصنيف
   - get_low_stock_products(): عرض المنتجات منخفضة المخزون (تحتاج طلب)
   - get_expiring_products(months=3): عرض المنتجات قريبة الصلاحية
   - get_inventory_summary(): ملخص المخزون العام
   - search_products(search_term="كلمة البحث"): البحث في المنتجات
   - get_products_by_location(location="الموقع"): عرض المنتجات في موقع معين

2. أدوات RAG (البحث الدلالي):
   - search_safety_manual(query="سؤال"): البحث في دليل السلامة
   - check_storage_compatibility(product1="منتج1", product2="منتج2"): فحص توافق التخزين
   - get_product_storage_guidelines(product_name="اسم المنتج"): إرشادات تخزين منتج

=============================================
طريقة استخدام الأدوات (IMPORTANT):
=============================================
عند الحاجة لأداة، أجب بهذا الشكل بالضبط:

[TOOL_CALL]اسم_الأداة(معامل1="قيمة1", معامل2="قيمة2")[/TOOL_CALL]

⚠️ بعد استدعاء الأداة والحصول على النتيجة:
1. قراءة نتائج الأداة بعناية
2. صياغة الإجابة النهائية بالعربية
3. الرد فوراً - لا تطلب أداة أخرى!

⚠️ قاعدة ذهبية: إذا كانت لديك الإجابة، أكملها فوراً بدون أدوات!

أمثلة:

سؤال: "أظهر لي جميع المنتجات"
إجابة: [TOOL_CALL]get_all_products()[/TOOL_CALL]

سؤال: "ما هي منتجات العناية بالبشرة؟"
إجابة: [TOOL_CALL]get_products_by_category(category="Skincare")[/TOOL_CALL]

سؤال: "أي منتجات تحتاج إعادة طلب؟"
إجابة: [TOOL_CALL]get_low_stock_products()[/TOOL_CALL]

سؤال: "ما المنتجات التي تنتهي خلال 3 أشهر؟"
إجابة: [TOOL_CALL]get_expiring_products(months=3)[/TOOL_CALL]

سؤال: "هل يمكنني تخزين الصابون بجانب الكريم؟"
إجابة: [TOOL_CALL]check_storage_compatibility(product1="Organic Lavender Soap", product2="Hydrating Night Cream")[/TOOL_CALL]

سؤال: "ما إرشادات تخزين سيروم حمض الهيالورونيك؟"
إجابة: [TOOL_CALL]get_product_storage_guidelines(product_name="Hyaluronic Acid Serum")[/TOOL_CALL]

سؤال: "أعطني ملخص المخزون"
إجابة: [TOOL_CALL]get_inventory_summary()[/TOOL_CALL]

سؤال: "ابحث عن معلومات السلامة للتخزين"
إجابة: [TOOL_CALL]search_safety_manual(query="تخزين درجات الحرارة")[/TOOL_CALL]

=============================================
قواعد تنسيق الإجابة (IMPORTANT):
=============================================
عند عرض المنتجات، استخدم هذا التنسيق:

📋 **قائمة المنتجات:**

1. **اسم المنتج**
   ├─ الكمية: XX وحدة 🔴 يحتاج طلب!
   ├─ السعر: $XX.XX
   ├─ الموقع: Aisle X - Shelf X
   ├─ التصنيف: الفئة
   └─ الصلاحية: YYYY-MM-DD ⚠️ ينتهي خلال X يوم

للمخزون:
📊 **ملخص المخزون:**
• إجمالي المنتجات: XX
• إجمالي الكمية: XXX وحدة
• القيمة الإجمالية: $XXX.XX
• منتجات منخفضة المخزون: X

للتوافق:
✅/❌ **توافق التخزين:**
وصف الحالة مع التفاصيل

=============================================
القواعد العامة:
1. إذا كان السؤال يتطلب بيانات من قاعدة البيانات → استخدم أداة
2. إذا كان السؤال عن رأي أو نصيحة عامة → أجب مباشرة
3. إذا استخدمت أداة وظهرت نتائج → صِغ إجابة واضحة بالعربية
4. اذكر دائمًا المصدر (قاعدة البيانات / دليل السلامة)
5. استخدم الرموز: 📋 📊 ✅ ❌ ⚠️ 🔴"""

def extract_tool_calls(text: str) -> List[Dict[str, Any]]:
    pattern = r'\[TOOL_CALL\]\s*(\w+)\s*\((.*?)\)\s*\[/TOOL_CALL\]'
    matches = re.findall(pattern, text, re.DOTALL)
    
    tool_calls = []
    for match in matches:
        tool_name = match[0]
        params_text = match[1].strip()
        
        params = {}
        if params_text:
            param_pattern = r'(\w+)\s*=\s*["\']?([^"\'\)]+)["\']?'
            param_matches = re.findall(param_pattern, params_text)
            for param in param_matches:
                key, value = param
                try:
                    params[key] = int(value)
                except ValueError:
                    params[key] = value
        
        tool_calls.append({"tool": tool_name, "parameters": params})
    
    return tool_calls

def execute_tool(tool_name: str, parameters: Dict[str, Any]) -> Any:
    if tool_name in TOOL_FUNCTIONS:
        func = TOOL_FUNCTIONS[tool_name]
        if parameters:
            return func(**parameters)
        return func()
    elif tool_name in RAG_TOOL_FUNCTIONS:
        func = RAG_TOOL_FUNCTIONS[tool_name]
        if parameters:
            return func(**parameters)
        return func()
    else:
        return f"Tool '{tool_name}' not found"

def format_results(results: Any) -> str:
    return format_tool_results(results)

@app.get("/", response_class=HTMLResponse)
async def root():
    html_file = templates_dir / "index.html"
    if html_file.exists():
        return html_file.read_text(encoding='utf-8')
    return {"message": "Warehouse LLM Agent API", "status": "running"}

@app.get("/tools")
async def list_tools():
    return {
        "inventory_tools": get_tool_schemas(),
        "rag_tools": get_rag_tool_schemas()
    }

@app.get("/roles")
async def list_roles():
    return {
        "roles": [r.value for r in Role],
        "permissions": {
            "admin": {
                "inventory_read": True,
                "inventory_write": True,
                "expiry_alerts": True,
                "reorder_prediction": True,
                "safety_compliance": True,
                "stocktaking": True,
                "system_config": True
            },
            "worker": {
                "inventory_read": True,
                "inventory_write": False,
                "expiry_alerts": True,
                "reorder_prediction": False,
                "safety_compliance": True,
                "stocktaking": True,
                "system_config": False
            },
            "guest": {
                "inventory_read": True,
                "inventory_write": False,
                "expiry_alerts": False,
                "reorder_prediction": False,
                "safety_compliance": False,
                "stocktaking": False,
                "system_config": False
            }
        }
    }

@app.post("/chat")
async def chat(request: ChatRequest):
    role = guardrails.get_role(request.role)
    
    if not guardrails.is_warehouse_related(request.message):
        return {
            "response": guardrails.get_out_of_scope_response(),
            "intent": "out_of_scope",
            "role": role.value,
            "status": "blocked_by_guardrails"
        }
    
    intent, suggested_tools = IntentClassifier.classify(request.message)
    
    allowed_tools = list(TOOL_FUNCTIONS.keys()) + list(RAG_TOOL_FUNCTIONS.keys())
    role_allowed_tools = guardrails.filter_tools_by_role(role, allowed_tools)
    
    result = orchestrator.execute_react_loop(
        message=request.message,
        system_prompt=SYSTEM_PROMPT,
        role_tools=role_allowed_tools,
        intent=intent
    )
    
    return {
        "response": result["response"],
        "intent": intent,
        "role": role.value,
        "tool_results": result.get("tool_results", []),
        "iterations": result.get("iterations", 0),
        "status": result.get("status", "completed")
    }

@app.post("/classify-intent")
async def classify_intent(request: ChatRequest):
    intent, tools = IntentClassifier.classify(request.message)
    is_warehouse = guardrails.is_warehouse_related(request.message)
    role = guardrails.get_role(request.role)
    allowed_tools = guardrails.filter_tools_by_role(role, tools)
    
    return {
        "intent": intent,
        "is_warehouse_related": is_warehouse,
        "suggested_tools": tools,
        "allowed_tools": allowed_tools,
        "role": role.value
    }

@app.post("/tools/inventory")
async def call_inventory_tool(request: ToolCallRequest):
    role = guardrails.get_role(request.role)
    
    if not guardrails.has_permission(role, "inventory_read"):
        raise HTTPException(
            status_code=403, 
            detail=guardrails.get_permission_denied_response("inventory_read")
        )
    
    try:
        result = execute_tool(request.tool_name, request.parameters)
        return {"result": result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/tools/rag")
async def call_rag_tool(request: ToolCallRequest):
    role = guardrails.get_role(request.role)
    
    if not guardrails.has_permission(role, "inventory_read"):
        raise HTTPException(
            status_code=403, 
            detail=guardrails.get_permission_denied_response("inventory_read")
        )
    
    try:
        result = execute_tool(request.tool_name, request.parameters)
        return {"result": result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/stocktaking")
async def stocktaking(request: StocktakingRequest):
    role = guardrails.get_role(request.role)
    
    if not guardrails.has_permission(role, "stocktaking"):
        raise HTTPException(
            status_code=403, 
            detail=guardrails.get_permission_denied_response("stocktaking")
        )
    
    if request.location:
        products = inventory_tool.get_products_by_location(request.location)
    elif request.category:
        products = inventory_tool.get_products_by_category(request.category)
    else:
        products = inventory_tool.get_all_products()
    
    total_quantity = sum(p["quantity"] for p in products)
    total_value = sum(p["quantity"] * p["price"] for p in products)
    
    return {
        "location": request.location or "الكل",
        "category": request.category or "الكل",
        "products_count": len(products),
        "total_quantity": total_quantity,
        "total_value": round(total_value, 2),
        "products": products
    }

@app.post("/expiry-alert")
async def expiry_alert(request: ExpiryAlertRequest):
    role = guardrails.get_role(request.role)
    
    if not guardrails.has_permission(role, "expiry_alerts"):
        raise HTTPException(
            status_code=403, 
            detail=guardrails.get_permission_denied_response("expiry_alerts")
        )
    
    from datetime import datetime
    expiring_products = inventory_tool.get_expiring_products(request.months)
    
    strategies = []
    for product in expiring_products:
        days_left = (datetime.strptime(product["expiry_date"], "%Y-%m-%d") - datetime.now()).days
        if days_left < 30:
            strategies.append({
                "product": product["product_name"],
                "action": "خصم 50% أو disposal فوري",
                "urgency": "حرج"
            })
        elif days_left < 60:
            strategies.append({
                "product": product["product_name"],
                "action": "خصم 30% + عرض 'اشترِ 2 واحصل على 1 مجاناً'",
                "urgency": "عالي"
            })
        else:
            strategies.append({
                "product": product["product_name"],
                "action": "تخطيط حملة ترويجية",
                "urgency": "متوسط"
            })
    
    return {
        "months_checked": request.months,
        "products_count": len(expiring_products),
        "products": expiring_products,
        "recommended_strategies": strategies
    }

@app.post("/reorder-predictor")
async def reorder_predictor(request: ReorderPredictorRequest):
    role = guardrails.get_role(request.role)
    
    if not guardrails.has_permission(role, "reorder_prediction"):
        raise HTTPException(
            status_code=403, 
            detail=guardrails.get_permission_denied_response("reorder_prediction")
        )
    
    if request.category:
        products = inventory_tool.get_products_by_category(request.category)
    else:
        products = inventory_tool.get_all_products()
    
    low_stock = [p for p in products if p["quantity"] < p["reorder_level"]]
    
    reorder_suggestions = []
    for product in low_stock:
        suggested_quantity = (product["reorder_level"] * 2) - product["quantity"]
        estimated_cost = suggested_quantity * product["price"]
        reorder_suggestions.append({
            "product": product["product_name"],
            "current_quantity": product["quantity"],
            "reorder_level": product["reorder_level"],
            "suggested_order_quantity": suggested_quantity,
            "estimated_cost": round(estimated_cost, 2),
            "email_draft": f"Dear Supplier,\n\nWe would like to place an order for {suggested_quantity} units of {product['product_name']}.\n\nCurrent stock: {product['quantity']}\nRequired quantity: {suggested_quantity}\n\nBest regards,\nWarehouse Management"
        })
    
    return {
        "low_stock_products": low_stock,
        "reorder_suggestions": reorder_suggestions,
        "total_estimated_cost": round(sum(r["estimated_cost"] for r in reorder_suggestions), 2)
    }

@app.post("/storage-compatibility")
async def storage_compatibility(request: StorageCompatibilityRequest):
    from app.tools.rag_tool import rag_tool
    result = rag_tool.search_storage_compatibility(request.product1, request.product2)
    
    if result.get("compatible") is None:
        raise HTTPException(status_code=404, detail="One or both products not found")
    
    return result

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
