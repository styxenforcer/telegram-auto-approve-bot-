"""
GK GS QUIZ BOT (@HottyApprovalBot) - entry point.

Run directly:
    python3 main.py

Run under PM2 (recommended for Termux persistence):
    pm2 start main.py --interpreter python3 --name hottyapprovalbot
"""

import logging

from telegram import Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    ChatJoinRequestHandler,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

import config
import firebase_db
import handlers

logger = logging.getLogger(__name__)


async def _post_init(application: Application) -> None:
    """Runs once after the bot has initialized; used for startup logging."""
    bot_user = await application.bot.get_me()
    logger.info("%s started as @%s (id=%s)", config.BOT_NAME, bot_user.username, bot_user.id)
    try:
        await firebase_db.set_system_status("Online")
    except Exception:
        logger.exception("Could not set system status to Online at startup.")


async def _post_shutdown(application: Application) -> None:
    try:
        await firebase_db.set_system_status("Offline")
    except Exception:
        logger.exception("Could not set system status to Offline at shutdown.")


def build_application() -> Application:
    application = (
        ApplicationBuilder()
        .token(config.BOT_TOKEN)
        .post_init(_post_init)
        .post_shutdown(_post_shutdown)
        .build()
    )

    # Order matters: track_pending_chat must run before/alongside the DM
    # so the chat_id is available when the user later taps "Verify Identity".
    application.add_handler(ChatJoinRequestHandler(handlers.track_pending_chat), group=0)
    application.add_handler(ChatJoinRequestHandler(handlers.handle_join_request), group=1)

    application.add_handler(CallbackQueryHandler(handlers.handle_callback))

    application.add_handler(CommandHandler("admin", handlers.admin_command))
    application.add_handler(CommandHandler("rules", handlers.rules_command))

    # Owner-only broadcast text capture. Excludes commands so /admin etc.
    # still route correctly.
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.handle_owner_text)
    )

    return application


def main() -> None:
    config.setup_logging()
    config.validate_config()
    firebase_db.init_firebase()

    application = build_application()

    logger.info("Starting polling loop...")
    application.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
