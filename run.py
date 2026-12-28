import logging
import os
import threading
import time

from telebot.apihelper import ApiTelegramException

from app import create_app
from app.config import env_flag

logger = logging.getLogger(__name__)

app = create_app()

with app.app_context():
    from bot_handler import bot, set_flask_app

set_flask_app(app)


def token_configured() -> bool:
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    return bool(token) and not token.startswith("replace-with-")


def set_webhook():
    webhook_url = os.environ.get("WEBHOOK_URL")
    if not webhook_url:
        logger.info("WEBHOOK_URL is not set; skipping webhook registration.")
        return
    try:
        bot.remove_webhook()
        time.sleep(1)
        bot.set_webhook(url=webhook_url)
        logger.info("Webhook set successfully: %s", webhook_url)
    except ApiTelegramException as exc:
        if "retry after" in str(exc):
            retry_after = int(str(exc).split("retry after ")[1])
            time.sleep(retry_after)
            set_webhook()
        else:
            logger.error("Failed to set webhook: %s", exc)


def start_polling():
    logger.info("Starting Telegram bot in polling mode")
    bot.remove_webhook()
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)


if __name__ == "__main__":
    debug = env_flag("FLASK_DEBUG", False)
    host = os.environ.get("FLASK_RUN_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    bot_mode = os.environ.get("BOT_MODE", "polling").strip().lower()

    if token_configured() and not os.environ.get("WERKZEUG_RUN_MAIN"):
        if bot_mode == "webhook":
            with app.app_context():
                set_webhook()
        elif bot_mode == "polling":
            threading.Thread(target=start_polling, daemon=True).start()

    app.run(host=host, port=port, debug=debug)
