import logging
import os
from datetime import datetime

import telebot
from dotenv import load_dotenv
from telebot import types

from app.config import BASE_DIR
from app.extensions import db
from app.models import Users

logger = logging.getLogger(__name__)

load_dotenv(dotenv_path=BASE_DIR / ".env", override=False)

flask_app = None
_PLACEHOLDER_TOKEN = "000000000:LOCALPLACEHOLDERTOKEN"


def set_flask_app(app):
    """Set the Flask app instance for use in bot handlers."""
    global flask_app
    flask_app = app


def _bot_token() -> str:
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if not token or token.startswith("replace-with-"):
        logger.warning("TELEGRAM_BOT_TOKEN is not set; bot API calls will fail until it is configured.")
        return _PLACEHOLDER_TOKEN
    return token


bot = telebot.TeleBot(_bot_token(), threaded=False)


def _redirect_url() -> str:
    if flask_app:
        return flask_app.config.get("REDIRECT_URL") or os.getenv("REDIRECT_URL") or "http://localhost:5000/send_message"
    return os.getenv("REDIRECT_URL") or "http://localhost:5000/send_message"


@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    bot.answer_callback_query(call.id, "This action is not available.")


def get_user_by_tg_id(tg_id):
    logger.debug("Looking up user with tg_id=%s", tg_id)
    if not flask_app:
        logger.error("No Flask app available for user lookup")
        return None
    with flask_app.app_context():
        return Users.query.filter_by(tg_id=tg_id).first()


def send_welcome(message, user_override=None):
    logger.debug("send_welcome called")
    user_obj = user_override or message.from_user
    tg_id = user_obj.id

    if not flask_app:
        logger.error("No Flask app available in send_welcome")
        bot.send_message(message.chat.id, "System error. Please try again.")
        return

    with flask_app.app_context():
        try:
            user = Users.query.filter_by(tg_id=tg_id).first()
        except Exception as exc:
            logger.error("Error during user lookup: %s", exc)
            bot.send_message(message.chat.id, "System error. Please try again.")
            return

        if not user:
            user = Users(
                tg_id=tg_id,
                username=user_obj.username,
                firstname=user_obj.first_name,
                lastname=user_obj.last_name,
                reg_date=datetime.now(),
            )
            db.session.add(user)
            db.session.commit()
            logger.info("New user registered: tg_id=%s", tg_id)

        services(message)


def services(message):
    """Show the messaging WebApp button."""
    logger.debug("Showing services menu for chat_id=%s", message.chat.id)
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.row(
        types.InlineKeyboardButton(
            "Send a message",
            web_app=types.WebAppInfo(url=_redirect_url()),
        )
    )
    bot.send_message(
        message.chat.id,
        "Tap the button to send a message to the office.\n\nCommands:\n/menu – show this menu again",
        reply_markup=markup,
    )


@bot.message_handler(commands=["start", "help"])
def handle_start(message):
    logger.debug("Received command: %s", message.text)
    send_welcome(message)


@bot.message_handler(commands=["menu"])
def handle_menu(message):
    services(message)


@bot.message_handler(func=lambda msg: True)
def fallback(msg):
    bot.reply_to(msg, "Please send /start to begin.")
