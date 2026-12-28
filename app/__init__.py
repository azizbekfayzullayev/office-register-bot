import logging
import os

import click
from dotenv import load_dotenv
from flask import Flask, redirect, request, url_for
from flask_cors import CORS
from flask_migrate import Migrate
from sqlalchemy import event
from sqlalchemy.engine import Engine

from .config import BASE_DIR, INSTANCE_DIR, Config, TestConfig, normalize_database_uri
from .extensions import api, csrf, db, limiter, login_manager
from .models import Admin, Categories

load_dotenv(dotenv_path=BASE_DIR / ".env", override=False)


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_conn, connection_record):
    import sqlite3

    if isinstance(dbapi_conn, sqlite3.Connection):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_app(config_object=None):
    app = Flask(
        __name__,
        static_folder=str(BASE_DIR / "static"),
        template_folder=str(BASE_DIR / "templates"),
        instance_path=str(INSTANCE_DIR),
    )
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)

    if config_object is None:
        config_object = TestConfig if os.environ.get("FLASK_TESTING") == "1" else Config
    app.config.from_object(config_object)

    if isinstance(config_object, dict):
        app.config.update(config_object)

    if not app.config.get("TESTING"):
        app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or app.config.get("SECRET_KEY")
        app.config["SQLALCHEMY_DATABASE_URI"] = normalize_database_uri(
            os.environ.get("DATABASE_URL")
            or os.environ.get("SQLALCHEMY_DATABASE_URI")
            or app.config.get("SQLALCHEMY_DATABASE_URI")
        )
        app.config["ALLOWED_ORIGIN"] = os.environ.get("ALLOWED_ORIGIN", app.config.get("ALLOWED_ORIGIN"))
        app.config["TELEGRAM_WEBHOOK_PATH"] = os.environ.get(
            "TELEGRAM_WEBHOOK_PATH", app.config.get("TELEGRAM_WEBHOOK_PATH", "/telegram/webhook")
        )
        app.config["REDIRECT_URL"] = os.environ.get("REDIRECT_URL", app.config.get("REDIRECT_URL"))

    if not app.config.get("SECRET_KEY"):
        if app.config.get("TESTING"):
            app.config["SECRET_KEY"] = "test-secret-key"
        else:
            raise RuntimeError("SECRET_KEY environment variable is required")

    app.config["SQLALCHEMY_DATABASE_URI"] = normalize_database_uri(
        app.config.get("SQLALCHEMY_DATABASE_URI")
    )

    CORS(app, origins=[app.config.get("ALLOWED_ORIGIN", "http://localhost:5000")])

    db.init_app(app)
    api.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)
    login_manager.login_view = "main.login"
    Migrate(app, db)

    logging.basicConfig(
        level=logging.DEBUG if app.debug else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    @login_manager.user_loader
    def load_user(admin_id):
        return db.session.get(Admin, int(admin_id))

    @login_manager.unauthorized_handler
    def unauthorized():
        if request.path.startswith("/api/"):
            # Return a plain dict so Flask-RESTX can serialize the 401 payload.
            return {"error": "Authentication required"}, 401
        return redirect(url_for("main.login"))

    from .routes import main as main_blueprint, telegram_webhook

    app.register_blueprint(main_blueprint)

    webhook_path = app.config.get("TELEGRAM_WEBHOOK_PATH", "/telegram/webhook")
    app.add_url_rule(webhook_path, endpoint="telegram_webhook", view_func=telegram_webhook, methods=["POST"])
    csrf.exempt(telegram_webhook)
    if api.blueprint:
        csrf.exempt(api.blueprint)

    @app.cli.command("init-db")
    def init_db_cmd():
        """Create database tables."""
        db.create_all()
        click.echo("Database tables created.")

    @app.cli.command("seed-demo")
    @click.option("--reset", is_flag=True, help="Drop existing tables before seeding.")
    def seed_demo_cmd(reset):
        """Insert fictional demo categories, users, messages, and admin accounts."""
        from .seed import seed_demo_data

        created = seed_demo_data(reset=reset)
        click.echo(f"Demo data ready: {created}")

    @app.cli.command("create-super-admin")
    @click.argument("username")
    @click.password_option()
    def create_super_admin_cmd(username, password):
        """Create a super admin account."""
        existing = Admin.query.filter_by(status="super_admin").first()
        if existing:
            click.echo(f"Super admin already exists: {existing.name}")
            return

        default_category = Categories.query.first()
        if not default_category:
            default_category = Categories(category_name="General", is_active=True)
            db.session.add(default_category)
            db.session.commit()

        admin = Admin(
            name=username,
            hemis_id=999999,
            hemis_lavozim="Super Administrator",
            status="super_admin",
            category_id=default_category.id,
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        click.echo(f"Super admin '{username}' created successfully.")

    with app.app_context():
        db.create_all()

    return app
