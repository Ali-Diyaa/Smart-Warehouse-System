import os
from dotenv import load_dotenv
from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
import arabic_reshaper
from bidi.algorithm import get_display

load_dotenv()

def print_arabic(text):
    if text:
        reshaped_text = arabic_reshaper.reshape(str(text))
        bidi_text = get_display(reshaped_text)
        return bidi_text
    return text

class LLMSetup:
    def __init__(self, model_name: str = "Qwen/Qwen2.5-7B-Instruct"):
        self.model_name = model_name
        self.llm = None
        self.chat_model = None
        self._initialize()
    
    def _initialize(self):
        self.llm = HuggingFaceEndpoint(
            repo_id=self.model_name,
            huggingfacehub_api_token=os.getenv("HUGGINGFACEHUB_API_TOKEN"),
            temperature=0.7,
            max_new_tokens=512
        )
        self.chat_model = ChatHuggingFace(llm=self.llm)
    
    def invoke(self, system_prompt: str, user_message: str) -> str:
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message)
        ]
        response = self.chat_model.invoke(messages)
        return response.content
    
    def invoke_with_history(self, messages: list) -> str:
        response = self.chat_model.invoke(messages)
        return response.content
    
    def format_arabic_output(self, text: str) -> str:
        return print_arabic(text)

llm_setup = LLMSetup()
