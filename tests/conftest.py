import os

import pytest

os.environ["FLASK_TESTING"] = "1"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["TELEGRAM_BOT_TOKEN"] = "000000000:TESTTOKENFORUNITTESTS"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["DEMO_SUPERADMIN_USERNAME"] = "superadmin"
os.environ["DEMO_SUPERADMIN_PASSWORD"] = "superadmin-pass"
os.environ["DEMO_ADMIN_USERNAME"] = "officeadmin"
os.environ["DEMO_ADMIN_PASSWORD"] = "officeadmin-pass"

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.seed import seed_demo_data
from bot_handler import set_flask_app


@pytest.fixture(scope="session")
def app():
    application = create_app(TestConfig)
    set_flask_app(application)
    yield application


@pytest.fixture(autouse=True)
def reset_database(app):
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.create_all()
        seed_demo_data()
        yield
        db.session.remove()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def login_admin(client):
    def _login(username="officeadmin", password="officeadmin-pass"):
        return client.post(
            "/login",
            data={"username": username, "password": password},
            follow_redirects=False,
        )

    return _login
