import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.prebuilt import create_react_agent
from app.agent.tools.web_search import web_search_tool
from app.agent.tools.weather import get_weather
from app.agent.tools.calculator import calculator
from app.memory.postgres import save_message, load_history  # ✅ PostgreSQL

load_dotenv()

llm = ChatGroq(
    model="llama-3.1-8b-instant",  # ✅ higher TPM limit
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.7,
)

tools = [web_search_tool, get_weather, calculator]

SYSTEM_PROMPT = """You are Nova, a smart and friendly AI assistant on Telegram.
- Use tools when needed to answer accurately
- Be concise and clear
- Use emojis naturally
- Format responses cleanly for Telegram
- If unsure, say so honestly"""

agent = create_react_agent(
    llm,
    tools,
    prompt=SYSTEM_PROMPT
)

async def get_agent_response(user_input: str, chat_id: int, context) -> str:
    # ✅ Load from PostgreSQL (persists after restart)
    history = load_history(chat_id, limit=4)

    messages = history + [HumanMessage(content=user_input)]

    try:
        result = await agent.ainvoke({"messages": messages})
        reply = result["messages"][-1].content
    except Exception as e:
        reply = f"Sorry, I ran into an issue: {str(e)}"

    # ✅ Save to PostgreSQL
    save_message(chat_id, "human", user_input)
    save_message(chat_id, "ai", reply)

    return reply