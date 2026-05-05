import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from app.agent.core import get_agent_response
from app.agent.tools.rag import build_vectorstore, answer_from_document, clear_document
from app.memory.postgres import clear_history, clear_document_record, get_message_count
from app.memory.redis import is_rate_limited, get_rate_limit_ttl, set_typing, is_typing, clear_typing
from app.memory.redis import clear_cached_history, clear_user_state

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ── Utilities ─────────────────────────────────────────────────

async def safe_reply(update: Update, text: str, reply_markup=None):
    """Handle 4096 char limit and Markdown parsing safely."""
    if not text:
        return

    msg_obj = update.callback_query.message if update.callback_query else update.message

    # Clean text to avoid Markdown parse errors
    try:
        if len(text) > 4096:
            for i in range(0, len(text), 4096):
                await msg_obj.reply_text(text[i:i+4096])
        else:
            await msg_obj.reply_text(
                text,
                parse_mode="Markdown",
                reply_markup=reply_markup
            )
    except Exception:
        # Fallback without Markdown if parse fails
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

    # ✅ Rate limiting
    if is_rate_limited(chat_id):
        ttl = get_rate_limit_ttl(chat_id)
        await update.message.reply_text(
            f"⏳ Slow down! Try again in {ttl} seconds."
        )
        return

    # ✅ Prevent duplicate requests
    if is_typing(chat_id):
        await update.message.reply_text("⏳ Still processing your last message...")
        return

    set_typing(chat_id)

    # Trim long inputs
    if len(user_input) > 800:
        user_input = user_input[:800]

    placeholder_msg = await update.message.reply_text("🤔 Thinking...")
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")

    try:
        doc_keywords = ["document", "file", "pdf", "summarize", "from the", "what does"]
        has_doc = chat_id in context.bot_data.get("docs", {})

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
        clear_typing(chat_id)  # ✅ Always clear typing state


# ── Command Handlers ──────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome_text = (
        "👋 Hey! I'm *Nova* — your AI assistant.\n\n"
        "🔍 Search the web\n"
        "🌤 Check weather\n"
        "📄 Read PDF files\n"
        "🧮 Calculate anything\n\n"
        "Just type anything and I'll help you out!"
    )
    await safe_reply(update, welcome_text, reply_markup=get_main_keyboard())


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "🧠 *Nova — Advanced Tools*\n\n"
        "🔍 *Web search* — Latest info from the web\n"
        "📺 *YouTube* — Summarize videos from links\n"
        "🌐 *URL Reader* — Read any website content\n"
        "📰 *News* — Get the latest headlines\n"
        "📄 *PDF reader* — Analyze uploaded documents\n"
        "🌤 *Weather* — Real-time city weather\n\n"
        "Just send a link or ask a question naturally!"
    )
    await safe_reply(update, help_text)


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    chat_id = update.effective_chat.id

    if query:
        await query.answer()

    clear_history(chat_id)          # PostgreSQL
    clear_document_record(chat_id)  # PostgreSQL
    clear_cached_history(chat_id)   # ✅ Redis
    clear_user_state(chat_id)       # ✅ Redis

    if "docs" in context.bot_data and chat_id in context.bot_data["docs"]:
        del context.bot_data["docs"][chat_id]
    context.user_data.clear()

    clear_text = "🧹 Cleared! Chat history and documents removed."
    if query:
        await query.edit_message_text(clear_text)
    else:
        await update.message.reply_text(clear_text)


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Works for both /stats command and stats button
    query   = update.callback_query
    chat_id = update.effective_chat.id

    if query:
        await query.answer()

    count     = get_message_count(chat_id)
    has_doc   = chat_id in context.bot_data.get("docs", {})
    doc_name  = context.bot_data.get("docs", {}).get(chat_id, "None")

    stats_text = (
        f"📊 *Nova Stats*\n\n"
        f"💬 Total messages: {count}\n"
        f"📄 Active document: {doc_name if has_doc else 'None'}"
    )

    if query:
        await query.edit_message_text(stats_text, parse_mode="Markdown")
    else:
        await safe_reply(update, stats_text)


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


# ── Inline Button Handlers ────────────────────────────────────

async def handle_search_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "🔍 *Web Search Mode*\n\n"
        "Just type what you're looking for!\n"
        "_Example: 'Latest AI news today'_",
        parse_mode="Markdown"
    )


async def handle_weather_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "🌤 *Weather Mode*\n\n"
        "Tell me a city name!\n"
        "_Example: 'Weather in Colombo'_",
        parse_mode="Markdown"
    )