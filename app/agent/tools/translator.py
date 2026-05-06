from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage
import os

@tool
def translate_text(text: str, target_language: str) -> str:
    """
    Translate text to a target language.
    Example: translate_text('Hello', 'Sinhala')
    """
    llm = ChatGroq(
        model="llama-3.1-8b-instant",
        api_key=os.getenv("GROQ_API_KEY"),
        temperature=0,
    )
    prompt = f"Translate the following text to {target_language}. Return only the translation, nothing else:\n\n{text}"
    result = llm.invoke([HumanMessage(content=prompt)])
    return f"🌐 Translation ({target_language}):\n{result.content}"