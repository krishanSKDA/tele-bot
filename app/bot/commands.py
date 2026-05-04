from telegram import Update
from telegram.ext import ContextTypes
from app.agent.tools.rag import clear_document
from app.memory.postgres import clear_history,clear_document_record,get_message_count

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) :
    await update.message.reply_text(
        "👋 Hey! I'm *Nova* — your AI assistant.\n\n"
        "Just type anything and I'll help you out!\n\n"
        "📌 Commands:\n"
        "/help — what I can do\n"
        "/clear — reset our conversation",
        parse_mode="Markdown"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) :
    await update.message.reply_text(
        "🧠 *Nova — Available Tools*\n\n"
        "🔍 Web search\n"
        "📄 Read PDF / files\n"
        "🌤 Weather info\n"
        "💬 General conversation\n\n"
        "Just ask me anything naturally!",
        parse_mode="Markdown"
    )


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat_id

    # Clear PostgreSQL history
    clear_history(chat_id)
    clear_document_record(chat_id)

    # Clear session cache
    context.user_data.clear()

    await update.message.reply_text(
        "🧹 Cleared! Chat history and documents removed."
    )

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat_id
    count = get_message_count(chat_id)
    await update.message.reply_text(
        f"📊 *Nova Stats*\n\n"
        f"💬 Total messages: {count}",
        parse_mode="Markdown"
    )