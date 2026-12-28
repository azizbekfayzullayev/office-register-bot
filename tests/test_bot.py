from types import SimpleNamespace
from unittest.mock import patch

from app.models import Users
from bot_handler import fallback, handle_menu, handle_start, send_welcome, services


def _message(text="/start", user_id=900777, chat_id=900777):
    user = SimpleNamespace(id=user_id, username="nina_demo", first_name="Nina", last_name="Brooks")
    chat = SimpleNamespace(id=chat_id)
    return SimpleNamespace(text=text, from_user=user, chat=chat, message_id=1)


def test_start_registers_new_user_and_shows_menu(app):
    message = _message()
    with patch("bot_handler.bot.send_message") as send_message:
        handle_start(message)

    user = Users.query.filter_by(tg_id=900777).first()
    assert user is not None
    assert user.firstname == "Nina"
    send_message.assert_called()
    args, kwargs = send_message.call_args
    assert "Tap the button" in args[1]
    assert kwargs.get("reply_markup") is not None


def test_start_does_not_duplicate_existing_user(app):
    message = _message(user_id=900001)
    with patch("bot_handler.bot.send_message"):
        send_welcome(message)
        send_welcome(message)
    assert Users.query.filter_by(tg_id=900001).count() == 1


def test_menu_sends_webapp_button(app):
    message = _message(text="/menu")
    with patch("bot_handler.bot.send_message") as send_message:
        handle_menu(message)
    send_message.assert_called_once()
    markup = send_message.call_args.kwargs["reply_markup"]
    button = markup.keyboard[0][0]
    assert button.web_app.url.endswith("/send_message")


def test_fallback_asks_for_start(app):
    message = _message(text="hello")
    with patch("bot_handler.bot.reply_to") as reply_to:
        fallback(message)
    reply_to.assert_called_once()
    assert "/start" in reply_to.call_args.args[1]


def test_services_uses_configured_redirect(app):
    message = _message()
    with patch("bot_handler.bot.send_message") as send_message:
        services(message)
    markup = send_message.call_args.kwargs["reply_markup"]
    assert markup.keyboard[0][0].text == "Send a message"
