import os
from dotenv import load_dotenv
from telegram.ext import (
    ApplicationBuilder,
    MessageHandler,
    CommandHandler,
    filters,
    CallbackQueryHandler,
)
from app.bot.handlers import handle_message, handle_document, handle_search_btn, handle_weather_btn
from app.bot.commands import start, help_command, clear, stats
from app.memory.postgres import init_db  
from app.memory.redis import ping_redis

load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

def main():
    init_db()  # Initialize database tables

    # Check Redis connection
    if ping_redis():
        print("✅ Redis connected.")
    else:
        print("⚠️ Redis not connected — running without cache.")
    app = ApplicationBuilder().token(TOKEN).build()

    # --- Commands ---
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("clear", clear))
    app.add_handler(CommandHandler("stats", stats)) # Added this

    # --- Callbacks (Buttons) ---
    app.add_handler(CallbackQueryHandler(clear, pattern="^clear$"))
    
    # Optional: Add placeholder handlers for search/weather if you want them to respond
    app.add_handler(CallbackQueryHandler(handle_search_btn, pattern="^search$"))
    app.add_handler(CallbackQueryHandler(handle_weather_btn, pattern="^weather$"))

    # --- File uploads ---
    # It is safer to filter for Document.MimeType if you only want PDFs/Texts
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document)) 

    # --- Free text ---
    # Important: This MUST be last, so it doesn't catch commands
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("🤖 Nova is running...")
    app.run_polling()

if __name__ == "__main__":
    main()