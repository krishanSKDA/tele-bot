import os
from dotenv import load_dotenv
from telegram.ext import (
    ApplicationBuilder, MessageHandler,
    CommandHandler, CallbackQueryHandler, filters,
)
from app.bot.handlers import (
    handle_message, handle_document,
    start, help_command, clear, stats,
    set_language,
    handle_search_btn, handle_weather_btn,
)
from app.memory.postgres import init_db
from app.memory.redis import ping_redis

load_dotenv()

TOKEN       = os.getenv("TELEGRAM_BOT_TOKEN")
SENTRY_DSN  = os.getenv("SENTRY_DSN", "")
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")  # e.g. https://yourdomain.com

# ✅ L4 — Sentry error monitoring
if SENTRY_DSN:
    import sentry_sdk
    sentry_sdk.init(dsn=SENTRY_DSN, traces_sample_rate=0.2)
    print("✅ Sentry connected.")


def main():
    init_db()

    if ping_redis():
        print("✅ Redis connected.")
    else:
        print("⚠️ Redis not available — running without cache.")

    app = ApplicationBuilder().token(TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start",   start))
    app.add_handler(CommandHandler("help",    help_command))
    app.add_handler(CommandHandler("clear",   clear))
    app.add_handler(CommandHandler("stats",   stats))
    app.add_handler(CommandHandler("setlang", set_language))  # ✅ L3

    # Inline button callbacks
    app.add_handler(CallbackQueryHandler(handle_search_btn,  pattern="^search$"))
    app.add_handler(CallbackQueryHandler(handle_weather_btn, pattern="^weather$"))
    app.add_handler(CallbackQueryHandler(stats,              pattern="^stats$"))
    app.add_handler(CallbackQueryHandler(clear,              pattern="^clear$"))

    # File uploads
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    # Free text
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("🤖 Nova is running...")

    # ✅ L4 — Webhook mode if URL is set, else polling
    if WEBHOOK_URL:
        print(f"🌐 Webhook mode: {WEBHOOK_URL}")
        app.run_webhook(
            listen="0.0.0.0",
            port=int(os.getenv("PORT", 8443)),
            url_path=TOKEN,
            webhook_url=f"{WEBHOOK_URL}/{TOKEN}",
        )
    else:
        app.run_polling()


if __name__ == "__main__":
    main()