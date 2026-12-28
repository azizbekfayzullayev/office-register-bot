"""Fictional demo data for local development. No real user records."""

import os
from datetime import datetime, timedelta

from .extensions import db
from .models import Admin, Categories, Messages, Users

DEMO_CATEGORIES = (
    "Admissions Office",
    "IT Support",
    "Student Affairs",
)

DEMO_USERS = (
    {"tg_id": 900001, "username": "alice_demo", "firstname": "Alice", "lastname": "Johnson"},
    {"tg_id": 900002, "username": "bob_demo", "firstname": "Bob", "lastname": "Smith"},
    {"tg_id": 900003, "username": "cara_demo", "firstname": "Cara", "lastname": "Nguyen"},
)

DEMO_MESSAGES = (
    {
        "tg_id": 900001,
        "category": "Admissions Office",
        "message": "Hello, when does the spring application window close?",
        "response": "Applications close on 15 March. You can submit documents through the portal.",
    },
    {
        "tg_id": 900002,
        "category": "IT Support",
        "message": "I cannot sign in to the student portal after resetting my password.",
        "response": None,
    },
    {
        "tg_id": 900003,
        "category": "Student Affairs",
        "message": "Could you share the office hours for academic advising this week?",
        "response": None,
    },
    {
        "tg_id": 900001,
        "category": "IT Support",
        "message": "The campus Wi-Fi drops in the library reading room.",
        "response": "Thanks for the report. Network staff will inspect that access point today.",
    },
)


def _require_demo_password(name: str, fallback: str) -> str:
    value = os.environ.get(name, fallback).strip()
    if not value:
        raise RuntimeError(f"{name} must be set to seed demo accounts")
    return value


def seed_demo_data(reset: bool = False) -> dict:
    """Create tables and insert fictional demo records if the database is empty."""
    if reset:
        db.drop_all()
    db.create_all()

    created = {"categories": 0, "users": 0, "admins": 0, "messages": 0}

    categories = {}
    for name in DEMO_CATEGORIES:
        category = Categories.query.filter_by(category_name=name).first()
        if category is None:
            category = Categories(category_name=name, is_active=True)
            db.session.add(category)
            created["categories"] += 1
        categories[name] = category
    db.session.flush()

    for payload in DEMO_USERS:
        user = Users.query.filter_by(tg_id=payload["tg_id"]).first()
        if user is None:
            db.session.add(Users(reg_date=datetime.now() - timedelta(days=3), **payload))
            created["users"] += 1
    db.session.flush()

    super_username = os.environ.get("DEMO_SUPERADMIN_USERNAME", "superadmin")
    super_password = _require_demo_password("DEMO_SUPERADMIN_PASSWORD", "change-me-superadmin")
    admin_username = os.environ.get("DEMO_ADMIN_USERNAME", "officeadmin")
    admin_password = _require_demo_password("DEMO_ADMIN_PASSWORD", "change-me-admin")

    if Admin.query.filter_by(name=super_username).first() is None:
        super_admin = Admin(
            name=super_username,
            hemis_id=1001,
            hemis_lavozim="Super Administrator",
            status="super_admin",
            category_id=categories["Admissions Office"].id,
        )
        super_admin.set_password(super_password)
        db.session.add(super_admin)
        created["admins"] += 1

    if Admin.query.filter_by(name=admin_username).first() is None:
        office_admin = Admin(
            name=admin_username,
            hemis_id=1002,
            hemis_lavozim="Office Administrator",
            status="oddiy",
            category_id=categories["IT Support"].id,
        )
        office_admin.set_password(admin_password)
        db.session.add(office_admin)
        created["admins"] += 1
    db.session.flush()

    office_admin = Admin.query.filter_by(name=admin_username).first()
    if Messages.query.count() == 0:
        now = datetime.now()
        for index, item in enumerate(DEMO_MESSAGES):
            category = categories[item["category"]]
            answered = bool(item["response"])
            db.session.add(
                Messages(
                    tg_id=item["tg_id"],
                    category_id=category.id,
                    message=item["message"],
                    status=answered,
                    message_date=now - timedelta(hours=6 - index),
                    response=item["response"],
                    response_date=(now - timedelta(hours=2)) if answered else None,
                    response_admin_id=office_admin.id if answered and category.id == office_admin.category_id else None,
                )
            )
            created["messages"] += 1

    db.session.commit()
    return created
