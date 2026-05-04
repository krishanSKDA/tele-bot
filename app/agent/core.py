import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.prebuilt import create_react_agent
from app.agent.tools.web_search import web_search_tool
from app.agent.tools.weather import get_weather
from app.agent.tools.calculator import calculator
from app.memory.postgres import save_message, load_history
from app.memory.redis import (   # ✅ Redis imports
    cache_history,
    get_cached_history,
    clear_cached_history,
)

load_dotenv()

llm = ChatGroq(
    model="llama-3.1-8b-instant",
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

agent = create_react_agent(llm, tools, prompt=SYSTEM_PROMPT)


async def get_agent_response(user_input: str, chat_id: int, context) -> str:
    # ✅ Try Redis cache first (fast)
    history = get_cached_history(chat_id)

    # ✅ Fallback to PostgreSQL if Redis is empty (e.g. after restart)
    if not history:
        history = load_history(chat_id, limit=4)

    messages = history + [HumanMessage(content=user_input)]

    try:
        result = await agent.ainvoke({"messages": messages})
        reply = result["messages"][-1].content
    except Exception as e:
        reply = f"Sorry, I ran into an issue: {str(e)}"

    # ✅ Save to both Redis (fast) and PostgreSQL (permanent)
    history.append(HumanMessage(content=user_input))
    history.append(AIMessage(content=reply))

    cache_history(chat_id, history[-4:])       # Redis — fast access
    save_message(chat_id, "human", user_input)  # PostgreSQL — permanent
    save_message(chat_id, "ai", reply)           # PostgreSQL — permanent

    return reply