from app.extensions import db
from app.models import Admin, Categories, Messages, Users


def test_password_hashing(app):
    admin = Admin.query.filter_by(name="officeadmin").first()
    assert admin is not None
    assert admin.password_hash != "officeadmin-pass"
    assert admin.check_password("officeadmin-pass")
    assert not admin.check_password("wrong-password")


def test_seeded_relationships(app):
    category = Categories.query.filter_by(category_name="IT Support").first()
    admin = Admin.query.filter_by(name="officeadmin").first()
    user = Users.query.filter_by(tg_id=900002).first()
    message = Messages.query.filter_by(tg_id=900002).first()

    assert category is not None
    assert admin.category_id == category.id
    assert user.firstname == "Bob"
    assert message.category_id == category.id
    assert message.user.username == "bob_demo"


def test_create_message_requires_existing_user(app):
    category = Categories.query.filter_by(category_name="Student Affairs").first()
    user = Users(
        tg_id=900099,
        username="drew_demo",
        firstname="Drew",
        lastname="Patel",
    )
    db.session.add(user)
    db.session.flush()
    message = Messages(
        tg_id=user.tg_id,
        category_id=category.id,
        message="Is the registrar open on Friday?",
    )
    db.session.add(message)
    db.session.commit()

    stored = Messages.query.filter_by(tg_id=900099).first()
    assert stored is not None
    assert stored.response is None
    assert stored.category.category_name == "Student Affairs"
