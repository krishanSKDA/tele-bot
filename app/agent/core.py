import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.prebuilt import create_react_agent

# Tool Imports
from app.agent.tools.web_search import web_search_tool
from app.agent.tools.weather import get_weather
from app.agent.tools.calculator import calculator
from app.agent.tools.extra_tools import (
    summarize_youtube,
    summarize_url,
    get_latest_news,
)

# Memory Imports
from app.memory.postgres import save_message, load_history
from app.memory.redis import (
    cache_history,
    get_cached_history,
    clear_cached_history,
)

load_dotenv()

# --- Model Setup ---
llm = ChatGroq(
    model="llama-3.1-8b-instant",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.7,
)

# --- Tools ---
tools = [
    web_search_tool,
    get_weather,
    calculator,
    summarize_youtube,
    summarize_url,
    get_latest_news,
]

# --- System Prompt ---
SYSTEM_PROMPT = """You are Nova, a smart and friendly AI assistant on Telegram.
- Use tools when needed to answer accurately.
- YouTube links? Use 'summarize_youtube'.
- Website links? Use 'summarize_url'.
- Current events? Use 'get_latest_news'.
- Be concise, clear, and use emojis naturally 🤖.
- Format responses cleanly for Telegram using Markdown.
- Keep your memory focused on the current conversation."""

# --- Agent Creation (FIXED: no state_modifier) ---
agent = create_react_agent(llm, tools)


# --- Main Function ---
async def get_agent_response(user_input: str, chat_id: int, context) -> str:
    """Processes user input, handles tool calls, and manages memory."""

    # 1. Load memory (Redis → fallback PostgreSQL)
    history = get_cached_history(chat_id)
    if not history:
        history = load_history(chat_id, limit=4)

    # Ensure list
    history = history or []

    # 2. Keep context small (last 4 messages only)
    history = history[-4:]

    # 3. Build message list (IMPORTANT: include SystemMessage every time)
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        *history,
        HumanMessage(content=user_input),
    ]

    try:
        # 4. Invoke agent
        result = await agent.ainvoke({"messages": messages})

        # Extract final reply safely
        reply = result["messages"][-1].content

    except Exception as e:
        error_str = str(e)

        # Handle Groq limits / payload issues
        if "413" in error_str or "rate_limit" in error_str.lower():
            reply = (
                "⚠️ Context too large or rate limited. "
                "I've cleared memory—please try again."
            )
            clear_cached_history(chat_id)
        else:
            reply = f"❌ Error: {error_str}"

    # 5. Update memory (keep only last 4 messages)
    new_history = history + [
        HumanMessage(content=user_input),
        AIMessage(content=reply),
    ]

    cache_history(chat_id, new_history[-4:])

    # Save permanently
    save_message(chat_id, "human", user_input)
    save_message(chat_id, "ai", reply)

    return reply