from unittest.mock import patch

from app.extensions import db
from app.models import Categories, Messages, Users


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_login_page_renders(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert b"Office Registrator" in response.data


def test_inbox_requires_login(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code in {302, 401}
    assert "/login" in response.headers.get("Location", "")


def test_login_success_and_inbox(client, login_admin):
    response = login_admin()
    assert response.status_code == 302
    inbox = client.get("/")
    assert inbox.status_code == 200
    assert b"I cannot sign in to the student portal" in inbox.data


def test_login_rejects_bad_password(client, login_admin):
    response = login_admin(password="wrong")
    assert response.status_code == 200
    assert b"Noto" in response.data
    assert b"foydalanuvchi nomi yoki parol" in response.data


def test_admin_sees_only_own_category(client, login_admin):
    login_admin()
    inbox = client.get("/")
    assert b"I cannot sign in to the student portal" in inbox.data
    assert b"spring application window" not in inbox.data


def test_logout(client, login_admin):
    login_admin()
    response = client.get("/logout", follow_redirects=False)
    assert response.status_code == 302
    inbox = client.get("/", follow_redirects=False)
    assert inbox.status_code == 302


def test_send_message_page_is_public(client):
    response = client.get("/send_message")
    assert response.status_code == 200
    assert b"IT Support" in response.data


def test_public_cannot_list_messages_or_users(client):
    messages = client.get("/api/messages")
    users = client.get("/api/users")
    admins = client.get("/api/admins")
    assert messages.status_code == 401
    assert users.status_code == 401
    assert admins.status_code == 401


def test_public_can_submit_webapp_message(client, app):
    category = Categories.query.filter_by(category_name="Student Affairs").first()
    response = client.post(
        "/api/messages",
        json={
            "tg_id": 900010,
            "category_id": category.id,
            "message": "Where can I pick up my student ID card?",
        },
    )
    assert response.status_code == 201
    stored = Messages.query.filter_by(tg_id=900010).first()
    assert stored is not None
    assert stored.message.startswith("Where can I pick up")
    assert Users.query.filter_by(tg_id=900010).first() is not None


def test_submit_message_rejects_invalid_payload(client):
    response = client.post("/api/messages", json={"message": "missing ids"})
    assert response.status_code == 400


def test_admin_can_reply_and_bot_is_notified(client, login_admin, app):
    login_admin()
    message = Messages.query.filter_by(tg_id=900002).first()
    with patch("app.routes.bot.send_message") as send_message:
        response = client.patch(
            f"/api/messages/{message.id}",
            json={"response": "Please try signing in again after clearing cookies."},
        )
    assert response.status_code == 200
    db_message = db.session.get(Messages, message.id)
    assert db_message.response.startswith("Please try signing in")
    assert db_message.status is True
    send_message.assert_called_once()


def test_admin_cannot_reply_to_other_category(client, login_admin):
    login_admin()
    other = Messages.query.join(Categories).filter(Categories.category_name == "Admissions Office").first()
    response = client.patch(
        f"/api/messages/{other.id}",
        json={"response": "Should not be allowed"},
    )
    assert response.status_code == 403


def test_poll_requires_login(client):
    response = client.get("/api/messages/poll")
    assert response.status_code in {302, 401}


def test_poll_returns_counts_for_admin(client, login_admin):
    login_admin()
    response = client.get("/api/messages/poll")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["counts"]["all"] >= 1
    assert "server_time" in payload


def test_super_admin_dashboard(client, login_admin):
    login_admin(username="superadmin", password="superadmin-pass")
    response = client.get("/super_admin")
    assert response.status_code == 200
    assert b"Super Admin" in response.data


def test_regular_admin_cannot_open_super_admin(client, login_admin):
    login_admin()
    response = client.get("/super_admin", follow_redirects=False)
    assert response.status_code == 302


def test_super_admin_can_add_category(client, login_admin):
    login_admin(username="superadmin", password="superadmin-pass")
    response = client.post(
        "/super_admin/add_category",
        json={"category_name": "Library Desk", "is_active": True},
    )
    assert response.status_code == 200
    assert response.get_json()["success"] is True
    assert Categories.query.filter_by(category_name="Library Desk").first() is not None


def test_regular_admin_cannot_add_category(client, login_admin):
    login_admin()
    response = client.post(
        "/super_admin/add_category",
        json={"category_name": "Should Fail", "is_active": True},
    )
    assert response.status_code == 403


def test_webhook_rejects_non_json(client):
    response = client.post("/telegram/webhook", data="not-json")
    assert response.status_code == 403


def test_webhook_accepts_json_update(client):
    update = {
        "update_id": 1,
        "message": {
            "message_id": 1,
            "date": 1700000000,
            "chat": {"id": 900001, "type": "private"},
            "from": {"id": 900001, "is_bot": False, "first_name": "Alice"},
            "text": "/start",
        },
    }
    with patch("app.routes.bot.process_new_updates") as process:
        response = client.post("/telegram/webhook", json=update)
    assert response.status_code == 200
    process.assert_called_once()
