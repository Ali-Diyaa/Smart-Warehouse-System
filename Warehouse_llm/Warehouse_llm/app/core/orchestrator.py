import json
import re
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum

class ToolCallParser:
    PATTERNS = [
        (r'\[TOOL_CALL\]\s*(\w+)\s*\((.*?)\)\s*\[/TOOL_CALL\]', re.DOTALL),
        (r'```tool_call\s*(\w+)\s*\((.*?)\)\s*```', re.DOTALL),
        (r'<tool_call>\s*(\w+)\s*\((.*?)\)\s*</tool_call>', re.DOTALL),
        (r'\{\s*"tool":\s*"(\w+)"\s*,\s*"parameters":\s*(\{.*?\})\s*\}', re.DOTALL),
    ]
    
    FALLBACK_PATTERN = r'([a-zA-Z_]\w*)\s*\(\s*(?:([^)]+?)\s*(?:,\s*)?)*\)'
    
    @classmethod
    def parse(cls, text: str) -> List[Dict[str, Any]]:
        tool_calls = []
        
        for pattern, flags in cls.PATTERNS:
            matches = re.findall(pattern, text, flags)
            if matches:
                for match in matches:
                    if isinstance(match, tuple) and len(match) >= 2:
                        tool_name = match[0]
                        params_text = match[1]
                        params = cls._parse_params(params_text)
                        if tool_name not in ["```", "tool"]:
                            tool_calls.append({
                                "tool": tool_name,
                                "parameters": params,
                                "confidence": "high"
                            })
                
                if tool_calls:
                    return tool_calls
        
        tool_calls = cls._fallback_parse(text)
        return tool_calls
    
    @classmethod
    def _parse_params(cls, params_text: str) -> Dict[str, Any]:
        params = {}
        if not params_text or not params_text.strip():
            return params
        
        params_text = params_text.strip()
        
        if params_text.startswith('{'):
            try:
                params = json.loads(params_text)
                return params
            except json.JSONDecodeError:
                pass
        
        param_patterns = [
            r'(\w+)\s*=\s*["\']([^"\']*)["\']',
            r'(\w+)\s*=\s*(\d+(?:\.\d+)?)',
            r'(\w+)\s*:\s*["\']([^"\']*)["\']',
            r'(\w+)\s*:\s*(\d+(?:\.\d+)?)',
        ]
        
        for pattern in param_patterns:
            matches = re.findall(pattern, params_text)
            for key, value in matches:
                try:
                    params[key] = int(value)
                except ValueError:
                    try:
                        params[key] = float(value)
                    except ValueError:
                        params[key] = value
        
        if not params and params_text:
            simple_pattern = r'["\']?([^"\'=,]+)["\']?'
            values = re.findall(simple_pattern, params_text)
            if len(values) == 1:
                try:
                    params = {"value": int(values[0]) if values[0].isdigit() else values[0]}
                except:
                    params = {"value": values[0]}
        
        return params
    
    @classmethod
    def _fallback_parse(cls, text: str) -> List[Dict[str, Any]]:
        tool_calls = []
        
        tool_pattern = r'([a-zA-Z_][a-zA-Z0-9_]*)\s*\('
        paren_count = 0
        start = -1
        
        for i, char in enumerate(text):
            if char == '(':
                if start == -1:
                    start = i
                paren_count += 1
            elif char == ')':
                paren_count -= 1
                if paren_count == 0 and start != -1:
                    func_call = text[start:i+1]
                    func_name = text[start:i]
                    params_text = text[start+1:i]
                    
                    if re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', func_name):
                        params = cls._parse_params(params_text)
                        tool_calls.append({
                            "tool": func_name,
                            "parameters": params,
                            "confidence": "low"
                        })
                    start = -1
        
        return tool_calls

class IntentClassifier:
    INTENT_PATTERNS = {
        "inventory": {
            "keywords": ["مخزون", "منتجات", "بضاعة", "عرض", "أظهر", "products", "inventory", "stock", "عرض"],
            "tools": ["get_all_products", "search_products", "get_inventory_summary"],
            "priority": 1
        },
        "category": {
            "keywords": ["تصنيف", "نوع", "فئة", "category", "type", "soap", "skincare", "makeup", "haircare", "bath"],
            "tools": ["get_products_by_category", "get_categories"],
            "priority": 2
        },
        "low_stock": {
            "keywords": ["منخفض", "ناقص", "احتياج", "طلب", "reorder", "low stock", "needs", "needs restock"],
            "tools": ["get_low_stock_products"],
            "priority": 3
        },
        "expiry": {
            "keywords": ["انتهاء", "صلاحية", "تاريخ", "تالف", "expire", "expiry", "تنتهي", "منتهي"],
            "tools": ["get_expiring_products"],
            "priority": 3
        },
        "location": {
            "keywords": ["موقع", "مكان", "رف", "corridor", "shelf", "aisle", "section", "zone", "مكان"],
            "tools": ["get_products_by_location"],
            "priority": 2
        },
        "storage": {
            "keywords": ["تخزين", "توافق", "compatible", "بجانب", "قرب", "حفظ"],
            "tools": ["check_storage_compatibility", "get_product_storage_guidelines"],
            "priority": 2
        },
        "safety": {
            "keywords": ["سلامة", "أمان", "danger", "hazard", "خطر", "إرشادات"],
            "tools": ["search_safety_manual"],
            "priority": 2
        },
        "greeting": {
            "keywords": ["مرحبا", "hello", "hi", "اهلا", "السلام", "greet"],
            "tools": [],
            "priority": 0
        },
        "thanks": {
            "keywords": ["شكرا", "thanks", "thank", "appreciate", "ممتن"],
            "tools": [],
            "priority": 0
        },
        "general": {
            "keywords": [],
            "tools": [],
            "priority": 10
        }
    }
    
    @classmethod
    def classify(cls, message: str) -> Tuple[str, List[str]]:
        message_lower = message.lower()
        scores = {}
        
        for intent, config in cls.INTENT_PATTERNS.items():
            score = 0
            for keyword in config["keywords"]:
                if keyword.lower() in message_lower:
                    score += 1
            
            if score > 0:
                scores[intent] = (score, config["priority"], config["tools"])
        
        if not scores:
            return "general", []
        
        sorted_intents = sorted(scores.items(), key=lambda x: (-x[1][0], x[1][1]))
        best_intent = sorted_intents[0][0]
        tools = sorted_intents[0][1][2]
        
        return best_intent, tools

class ReActOrchestrator:
    def __init__(self, llm_setup, tool_functions: Dict[str, callable], rag_tool_functions: Dict[str, callable]):
        self.llm = llm_setup
        self.tool_functions = tool_functions
        self.rag_tool_functions = rag_tool_functions
        self.max_iterations = 3
    
    def execute_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Tuple[Any, Optional[str]]:
        try:
            if tool_name in self.tool_functions:
                func = self.tool_functions[tool_name]
                result = func(**parameters) if parameters else func()
                return result, None
            elif tool_name in self.rag_tool_functions:
                func = self.rag_tool_functions[tool_name]
                result = func(**parameters) if parameters else func()
                return result, None
            else:
                return None, f"Tool '{tool_name}' not found"
        except TypeError as e:
            return None, f"Parameter error: {str(e)}"
        except Exception as e:
            return None, f"Execution error: {str(e)}"
    
    def execute_react_loop(
        self, 
        message: str, 
        system_prompt: str, 
        role_tools: Optional[List[str]] = None,
        intent: Optional[str] = None
    ) -> Dict[str, Any]:
        tool_results_history = []
        iterations = 0
        
        current_prompt = system_prompt + f"\n\nالسؤال: {message}"
        if intent:
            current_prompt += f"\n\n[Intent detected: {intent}]"
        
        llm_response = self.llm.invoke(current_prompt, "")
        iterations += 1
        
        if role_tools:
            llm_response = self._filter_tool_calls(llm_response, role_tools)
        
        tool_calls = ToolCallParser.parse(llm_response)
        
        if not tool_calls:
            return {
                "response": llm_response,
                "tool_results": [],
                "iterations": iterations,
                "status": "direct_response"
            }
        
        for call in tool_calls:
            tool_name = call["tool"]
            params = call["parameters"]
            
            if role_tools and tool_name not in role_tools:
                tool_results_history.append({
                    "tool": tool_name,
                    "error": f"Permission denied: {tool_name} not allowed for this role"
                })
                continue
            
            result, error = self.execute_tool(tool_name, params)
            if error:
                tool_results_history.append({
                    "tool": tool_name,
                    "error": error
                })
            else:
                tool_results_history.append({
                    "tool": tool_name,
                    "result": result
                })
        
        while iterations < self.max_iterations:
            iterations += 1
            
            final_prompt = system_prompt + f"""
[CONTEXT]
Question: {message}
Intent: {intent or 'general'}

[TOOL RESULTS]
{json.dumps(tool_results_history, ensure_ascii=False, indent=2, default=str)}

IMPORTANT:
- لا تستدعي أي أداة أخرى - لقد حصلت على كل النتائج
- صِغ الإجابة بالعربية فوراً
- اذكر المصدر (قاعدة البيانات / دليل السلامة)
- اذكر الكميات والأسعار إن وجدت"""
            
            final_response = self.llm.invoke(final_prompt, "")
            
            if role_tools:
                final_response = self._filter_tool_calls(final_response, role_tools)
            
            final_tool_calls = ToolCallParser.parse(final_response)
            
            if not final_tool_calls:
                return {
                    "response": final_response,
                    "tool_results": tool_results_history,
                    "iterations": iterations,
                    "status": "completed"
                }
            
            if iterations >= self.max_iterations:
                return {
                    "response": final_response + "\n\n[تحذير: تم الوصول للحد الأقصى من التكرارات]",
                    "tool_results": tool_results_history,
                    "iterations": iterations,
                    "status": "max_iterations_reached"
                }
            
            for call in final_tool_calls:
                tool_name = call["tool"]
                params = call["parameters"]
                
                if role_tools and tool_name not in role_tools:
                    continue
                
                result, error = self.execute_tool(tool_name, params)
                tool_results_history.append({
                    "tool": tool_name,
                    "result": result if not error else None,
                    "error": error
                })
        
        return {
            "response": "تم تنفيذ بعض الأدوات لكن لم يتم الوصول لإجابة نهائية واضحة.",
            "tool_results": tool_results_history,
            "iterations": iterations,
            "status": "partial"
        }
    
    def _filter_tool_calls(self, text: str, allowed_tools: List[str]) -> str:
        for pattern, flags in ToolCallParser.PATTERNS:
            matches = re.findall(pattern, text, flags)
            for match in matches:
                if isinstance(match, tuple) and len(match) >= 1:
                    tool_name = match[0]
                    if tool_name not in allowed_tools:
                        if isinstance(match, tuple):
                            full_match = pattern.replace('(\w+)', tool_name, 1)
                            if len(match) > 1:
                                full_match = full_match.replace('(.*?)', match[1], 1)
                        text = text.replace(str(match), f"[TOOL_CALL]PERMISSION_DENIED[/TOOL_CALL]")
        return text

def format_tool_results(results: Any) -> str:
    from datetime import datetime
    import json
    
    if isinstance(results, list):
        if len(results) == 0:
            return "لا توجد نتائج"
        
        if all(isinstance(r, dict) and ("product_name" in r or "name" in r) for r in results):
            formatted = "📋 **قائمة المنتجات:**\n\n"
            for i, p in enumerate(results, 1):
                name = p.get('product_name', p.get('name', 'غير محدد'))
                
                expiry_status = ""
                if "expiry_date" in p:
                    try:
                        days_left = (datetime.strptime(p["expiry_date"], "%Y-%m-%d") - datetime.now()).days
                        if days_left < 0:
                            expiry_status = " ⚠️ منتهي الصلاحية!"
                        elif days_left < 90:
                            expiry_status = f" ⚠️ ينتهي خلال {days_left} يوم"
                    except:
                        pass
                
                stock_status = ""
                if "quantity" in p and "reorder_level" in p:
                    if p["quantity"] < p["reorder_level"]:
                        stock_status = " 🔴 يحتاج طلب!"
                
                formatted += f"{i}. **{name}**\n"
                formatted += f"   ├─ الكمية: {p.get('quantity', p.get('stock_level', 0))} وحدة{stock_status}\n"
                formatted += f"   ├─ السعر: ${p.get('price', p.get('unit_price', 0)):.2f}\n"
                formatted += f"   ├─ الموقع: {p.get('location', p.get('storage_location_id', 'غير محدد'))}\n"
                formatted += f"   ├─ التصنيف: {p.get('category', 'غير محدد')}\n"
                if "expiry_date" in p:
                    formatted += f"   └─ الصلاحية: {p.get('expiry_date', 'غير محدد')}{expiry_status}\n"
                elif "brand" in p:
                    formatted += f"   └─ الماركة: {p.get('brand', 'غير محدد')}\n"
                formatted += "\n"
            return formatted
        
        return json.dumps(results, ensure_ascii=False, indent=2, default=str)
    
    elif isinstance(results, dict):
        if "total_products" in results:
            formatted = "📊 **ملخص المخزون:**\n\n"
            formatted += f"• إجمالي المنتجات: {results.get('total_products', 0)}\n"
            formatted += f"• إجمالي الكمية: {results.get('total_quantity', 0)} وحدة\n"
            formatted += f"• القيمة الإجمالية: ${results.get('total_value', 0):.2f}\n"
            formatted += f"• منتجات منخفضة المخزون: {results.get('low_stock_count', 0)}\n"
            return formatted
        
        if "compatible" in results:
            if results["compatible"] is True:
                return f"✅ **توافق التخزين:**\n\n{results.get('reason', '')}\n\n📍 **{results['product1']['name']}:** {results['product1']['storage']}\n📍 **{results['product2']['name']}:** {results['product2']['storage']}"
            elif results["compatible"] is False:
                return f"❌ **عدم توافق التخزين:**\n\n{results.get('reason', '')}\n\n📍 **{results['product1']['name']}:** لا يتوافق مع {results['product1']['incompatible_with']}\n📍 **{results['product2']['name']}:** لا يتوافق مع {results['product2']['incompatible_with']}"
            else:
                return f"⚠️ {results.get('reason', 'لم يتم العثور على المنتج')}"
        
        return json.dumps(results, ensure_ascii=False, indent=2, default=str)
    
    else:
        return str(results)
