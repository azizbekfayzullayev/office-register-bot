from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class Users(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tg_id = db.Column(db.BigInteger, unique=True, nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=True)
    firstname = db.Column(db.String(50), nullable=True)
    lastname = db.Column(db.String(50), nullable=True)
    reg_date = db.Column(db.DateTime, nullable=False, default=datetime.now)

    messages = db.relationship("Messages", back_populates="user", lazy=True)


class Categories(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category_name = db.Column(db.String(50), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    date_created = db.Column(db.DateTime, default=datetime.now)

    admins = db.relationship("Admin", back_populates="category", lazy=True)
    messages = db.relationship("Messages", back_populates="category", lazy=True)


class Admin(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    hemis_id = db.Column(db.Integer, nullable=False)
    hemis_lavozim = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(20), default="oddiy")
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    category = db.relationship("Categories", back_populates="admins", lazy=True)
    messages = db.relationship("Messages", back_populates="admin", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Messages(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tg_id = db.Column(db.BigInteger, db.ForeignKey("users.tg_id"), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    message = db.Column(db.String(2000), nullable=False)
    status = db.Column(db.Boolean, default=False)
    message_date = db.Column(db.DateTime, nullable=True, default=datetime.now)
    response = db.Column(db.String(2000), nullable=True)
    response_date = db.Column(db.DateTime, nullable=True, default=None)
    response_admin_id = db.Column(db.Integer, db.ForeignKey("admin.id"), nullable=True, default=None)

    category = db.relationship("Categories", back_populates="messages", lazy=True)
    admin = db.relationship("Admin", back_populates="messages", lazy=True)
    user = db.relationship("Users", back_populates="messages", lazy=True)
