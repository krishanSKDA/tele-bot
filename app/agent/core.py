import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.prebuilt import create_react_agent

from app.agent.tools.web_search import web_search_tool
from app.agent.tools.weather import get_weather
from app.agent.tools.calculator import calculator
from app.agent.tools.translator import translate_text
from app.agent.tools.extra_tools import summarize_youtube, summarize_url, get_latest_news
from app.memory.postgres import save_message, load_history, get_or_create_profile
from app.memory.redis import (
    cache_history, get_cached_history, clear_cached_history,
    cache_profile, get_cached_profile,
)

load_dotenv()

llm = ChatGroq(
    model="llama-3.1-8b-instant",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.7,
)

tools = [
    web_search_tool,
    get_weather,
    calculator,
    translate_text,
    summarize_youtube,
    summarize_url,
    get_latest_news,
]

agent = create_react_agent(llm, tools)


def build_system_prompt(profile: dict) -> str:
    """Build personalized system prompt per user."""        # ✅ L3
    name     = profile.get("name") or "there"
    language = profile.get("language", "en")
    timezone = profile.get("timezone", "Asia/Colombo")

    lang_note = (
        f"The user prefers {language} language — respond in {language} when possible."
        if language != "en" else ""
    )

    return f"""You are Nova, a smart and friendly AI assistant on Telegram.
- The user's name is {name}. Address them by name occasionally.
- Timezone: {timezone}. Use this for time-related questions.
- {lang_note}
- Use tools when needed to answer accurately.
- YouTube links? Use 'summarize_youtube'.
- Website links? Use 'summarize_url'.
- Current events? Use 'get_latest_news'.
- Translations? Use 'translate_text'.
- Be concise, clear, and use emojis naturally.
- Format responses cleanly for Telegram using Markdown."""


async def get_agent_response(user_input: str, chat_id: int, context) -> str:
    # ✅ Load profile (Redis → PostgreSQL)
    profile = get_cached_profile(chat_id)
    if not profile:
        tg_user = context._user_id if hasattr(context, "_user_id") else None
        profile = get_or_create_profile(chat_id)
        if profile:
            cache_profile(chat_id, profile)

    # ✅ Load history (Redis → PostgreSQL)
    history = get_cached_history(chat_id)
    if not history:
        history = load_history(chat_id, limit=4)

    history = (history or [])[-4:]

    # ✅ Dynamic system prompt
    system_prompt = build_system_prompt(profile)

    messages = [
        SystemMessage(content=system_prompt),
        *history,
        HumanMessage(content=user_input),
    ]

    try:
        result = await agent.ainvoke({"messages": messages})
        reply  = result["messages"][-1].content
    except Exception as e:
        error_str = str(e)
        if "413" in error_str or "rate_limit" in error_str.lower():
            reply = "⚠️ Rate limited. Memory cleared — please try again."
            clear_cached_history(chat_id)
        else:
            reply = f"❌ Error: {error_str}"

    # Save
    new_history = history + [HumanMessage(content=user_input), AIMessage(content=reply)]
    cache_history(chat_id, new_history[-4:])
    save_message(chat_id, "human", user_input)
    save_message(chat_id, "ai", reply)

    return reply