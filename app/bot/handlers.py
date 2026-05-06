import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from app.agent.core import get_agent_response
from app.agent.tools.rag import build_vectorstore, answer_from_document, clear_document
from app.memory.postgres import (
    clear_history, clear_document_record, get_message_count,
    get_or_create_profile, update_profile, get_profile,
)
from app.memory.redis import (
    is_rate_limited, get_rate_limit_ttl,
    set_typing, is_typing, clear_typing,
    clear_cached_history, clear_user_state,
    cache_profile, get_cached_profile,
)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ── Utilities ─────────────────────────────────────────────────

async def safe_reply(update: Update, text: str, reply_markup=None):
    if not text:
        return
    msg_obj = update.callback_query.message if update.callback_query else update.message
    try:
        if len(text) > 4096:
            for i in range(0, len(text), 4096):
                await msg_obj.reply_text(text[i:i+4096])
        else:
            await msg_obj.reply_text(text, parse_mode="Markdown", reply_markup=reply_markup)
    except Exception:
        await msg_obj.reply_text(text, reply_markup=reply_markup)


def get_main_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("🔍 Search",  callback_data="search"),
            InlineKeyboardButton("🌤 Weather", callback_data="weather"),
        ],
        [
            InlineKeyboardButton("📊 Stats",   callback_data="stats"),
            InlineKeyboardButton("🧹 Clear",   callback_data="clear"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


# ── Message Handler ───────────────────────────────────────────

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_input = update.message.text
    chat_id    = update.message.chat_id

    if is_rate_limited(chat_id):
        ttl = get_rate_limit_ttl(chat_id)
        await update.message.reply_text(f"⏳ Slow down! Try again in {ttl}s.")
        return

    if is_typing(chat_id):
        await update.message.reply_text("⏳ Still processing your last message...")
        return

    set_typing(chat_id)

    if len(user_input) > 800:
        user_input = user_input[:800]
        await update.message.reply_text("⚠️ Message trimmed to 800 characters.")

    placeholder_msg = await update.message.reply_text("🤔 Thinking...")
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")

    try:
        doc_keywords = ["document", "file", "pdf", "summarize", "from the", "what does"]
        has_doc      = chat_id in context.bot_data.get("docs", {})

        if has_doc and any(k in user_input.lower() for k in doc_keywords):
            response = answer_from_document(user_input, chat_id)
        else:
            response = await get_agent_response(user_input, chat_id, context)

        if len(response) > 4096:
            await placeholder_msg.delete()
            await safe_reply(update, response)
        else:
            try:
                await placeholder_msg.edit_text(response, parse_mode="Markdown")
            except Exception:
                await placeholder_msg.edit_text(response)

    except Exception as e:
        await placeholder_msg.edit_text(f"❌ Error: {str(e)}")
    finally:
        clear_typing(chat_id)


# ── Commands ──────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id  = update.effective_chat.id
    tg_user  = update.effective_user

    # ✅ L3 — Create profile on first start
    name     = tg_user.first_name if tg_user else None
    username = tg_user.username   if tg_user else None
    profile  = get_or_create_profile(chat_id, name=name, username=username)
    cache_profile(chat_id, profile)

    display_name = profile.get("name") or "there"

    welcome_text = (
        f"👋 Hey {display_name}! I'm *Nova* — your AI assistant.\n\n"
        "🔍 Search the web\n"
        "🌤 Check weather\n"
        "📄 Read PDF files\n"
        "🧮 Calculate anything\n"
        "📺 Summarize YouTube videos\n"
        "🌐 Read any URL\n\n"
        "Just type anything and I'll help you out!"
    )
    await safe_reply(update, welcome_text, reply_markup=get_main_keyboard())


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "🧠 *Nova — Available Tools*\n\n"
        "🔍 *Web search* — Latest info from the web\n"
        "📺 *YouTube* — Summarize any video\n"
        "🌐 *URL Reader* — Read any website\n"
        "📰 *News* — Latest headlines\n"
        "🌤 *Weather* — Real-time city weather\n"
        "📄 *PDF reader* — Analyze documents\n"
        "🧮 *Calculator* — Math expressions\n"
        "🌍 *Translator* — Translate any text\n\n"
        "/stats — your usage\n"
        "/setlang — set language\n"
        "/clear — reset everything"
    )
    await safe_reply(update, help_text)


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    chat_id = update.effective_chat.id

    if query:
        await query.answer()

    clear_history(chat_id)
    clear_document_record(chat_id)
    clear_cached_history(chat_id)
    clear_user_state(chat_id)

    if "docs" in context.bot_data and chat_id in context.bot_data["docs"]:
        del context.bot_data["docs"][chat_id]
    context.user_data.clear()

    clear_text = "🧹 Cleared! Chat history and documents removed."
    if query:
        await query.edit_message_text(clear_text)
    else:
        await update.message.reply_text(clear_text)


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    chat_id = update.effective_chat.id

    if query:
        await query.answer()

    count    = get_message_count(chat_id)
    profile  = get_cached_profile(chat_id) or get_profile(chat_id)
    has_doc  = chat_id in context.bot_data.get("docs", {})
    doc_name = context.bot_data.get("docs", {}).get(chat_id, "None")

    stats_text = (
        f"📊 *Nova Stats*\n\n"
        f"👤 Name: {profile.get('name', 'Unknown')}\n"
        f"🌍 Language: {profile.get('language', 'en')}\n"
        f"🕐 Timezone: {profile.get('timezone', 'Asia/Colombo')}\n"
        f"💬 Total messages: {count}\n"
        f"📄 Active document: {doc_name if has_doc else 'None'}"
    )

    if query:
        await query.edit_message_text(stats_text, parse_mode="Markdown")
    else:
        await safe_reply(update, stats_text)


async def set_language(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """✅ L3 — /setlang sinhala"""
    chat_id = update.effective_chat.id
    args    = context.args

    if not args:
        await update.message.reply_text(
            "Usage: `/setlang <language>`\n"
            "Example: `/setlang Sinhala`",
            parse_mode="Markdown"
        )
        return

    language = args[0].capitalize()
    update_profile(chat_id, language=language)

    # Refresh cache
    profile = get_profile(chat_id)
    cache_profile(chat_id, profile)

    await update.message.reply_text(f"✅ Language set to *{language}*!", parse_mode="Markdown")


# ── Document Handler ──────────────────────────────────────────

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat_id
    doc     = update.message.document

    if not doc.file_name.lower().endswith((".pdf", ".txt")):
        await update.message.reply_text("⚠️ Only PDF and TXT files are supported.")
        return

    status_msg = await update.message.reply_text("📥 Uploading and processing...")

    try:
        file      = await context.bot.get_file(doc.file_id)
        file_path = os.path.join(UPLOAD_DIR, f"{chat_id}_{doc.file_name}")
        await file.download_to_drive(file_path)

        chunk_count = build_vectorstore(file_path, chat_id)

        if "docs" not in context.bot_data:
            context.bot_data["docs"] = {}
        context.bot_data["docs"][chat_id] = doc.file_name

        await status_msg.edit_text(
            f"✅ *{doc.file_name}* loaded!\n"
            f"📊 {chunk_count} chunks indexed.\n"
            "Ask me anything about it!",
            parse_mode="Markdown"
        )
    except Exception as e:
        await status_msg.edit_text(f"❌ Failed: {str(e)}")


# ── Inline Buttons ────────────────────────────────────────────

async def handle_search_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "🔍 *Web Search Mode*\n\nJust type what you're looking for!\n"
        "_Example: 'Latest AI news today'_",
        parse_mode="Markdown"
    )


async def handle_weather_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "🌤 *Weather Mode*\n\nTell me a city name!\n"
        "_Example: 'Weather in Colombo'_",
        parse_mode="Markdown"
    )