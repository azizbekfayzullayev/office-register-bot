import logging
from datetime import datetime

import telebot
from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from flask_restx import Namespace, Resource
from sqlalchemy import func

from bot_handler import bot

from .api_modals import (
    admin_input_modal,
    admin_modal,
    categories_input_modal,
    categories_modal,
    messages_input_modal,
    messages_modal,
    messages_response_modal,
    users_input_modal,
    users_modal,
)
from .extensions import api, db, limiter
from .models import Admin, Categories, Messages, Users

logger = logging.getLogger(__name__)

main = Blueprint("main", __name__)


def telegram_webhook():
    if request.headers.get("content-type") == "application/json":
        json_string = request.get_data().decode("utf-8")
        update = telebot.types.Update.de_json(json_string)
        if update is not None:
            with current_app.app_context():
                bot.process_new_updates([update])
        return "", 200
    logger.warning("Invalid content type: %s", request.headers.get("content-type"))
    return "", 403


@main.route("/health")
def health():
    return jsonify({"status": "ok"})


@main.route("/")
@login_required
def index():
    filter_type = request.args.get("filter", "all")
    page = request.args.get("page", 1, type=int)
    per_page = 20
    base_query = Messages.query.filter_by(category_id=current_user.category_id)

    count_all = base_query.count()
    count_answered = base_query.filter(Messages.response.isnot(None), Messages.response != "").count()
    count_unanswered = base_query.filter((Messages.response.is_(None)) | (Messages.response == "")).count()

    query = base_query
    if filter_type == "answered":
        query = query.filter(Messages.response.isnot(None), Messages.response != "")
    elif filter_type == "unanswered":
        query = query.filter((Messages.response.is_(None)) | (Messages.response == ""))

    pagination = query.order_by(Messages.message_date.desc()).paginate(page=page, per_page=per_page, error_out=False)
    messages = pagination.items
    categories = [current_user.category] if hasattr(current_user, "category") else []

    return render_template(
        "index.html",
        categories=categories,
        admins=current_user,
        messages=messages,
        filter_type=filter_type,
        pagination=pagination,
        messages_count={
            "all": count_all,
            "answered": count_answered,
            "unanswered": count_unanswered,
        },
    )


@main.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        admin = Admin.query.filter_by(name=username).first()
        if admin and admin.check_password(password):
            login_user(admin)
            return redirect(url_for("main.index"))
        flash("Noto'g'ri foydalanuvchi nomi yoki parol")
    return render_template("login.html")


@main.route("/send_message")
def send_message():
    categories = Categories.query.filter_by(is_active=True).all()
    return render_template("send_message.html", categories=categories)


@main.route("/answer/<int:message_id>", methods=["POST"])
@login_required
def answer_message(message_id):
    msg = Messages.query.get_or_404(message_id)

    if msg.category_id != current_user.category_id:
        return "Forbidden", 403
    msg.response = request.form["response"]
    msg.response_date = datetime.now()
    msg.response_admin_id = current_user.id
    msg.status = True
    db.session.commit()
    return redirect(url_for("main.index"))


@main.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("main.login"))


@main.route("/api/messages/poll")
@login_required
def poll_messages():
    since = request.args.get("since", "")
    category_id = current_user.category_id

    base_query = Messages.query.filter_by(category_id=category_id)

    count_all = base_query.count()
    count_answered = base_query.filter(Messages.response.isnot(None), Messages.response != "").count()
    count_unanswered = base_query.filter((Messages.response.is_(None)) | (Messages.response == "")).count()

    new_messages = []
    if since:
        try:
            since_dt = datetime.strptime(since, "%Y-%m-%d %H:%M:%S")
            new_msgs = base_query.filter(Messages.message_date > since_dt).order_by(Messages.message_date.desc()).all()
            for msg in new_msgs:
                user_name = ""
                if msg.user:
                    user_name = f"{msg.user.firstname or ''} {msg.user.lastname or ''}".strip()
                new_messages.append({
                    "id": msg.id,
                    "tg_id": msg.tg_id,
                    "user_name": user_name,
                    "message": msg.message,
                    "date": msg.message_date.strftime("%d.%m.%Y %H:%M") if msg.message_date else "",
                    "status": "Answered" if msg.response else "Pending",
                    "response": msg.response or "",
                })
        except ValueError:
            pass

    return jsonify({
        "counts": {
            "all": count_all,
            "answered": count_answered,
            "unanswered": count_unanswered,
        },
        "new_messages": new_messages,
        "server_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })


ns = Namespace("office", description="Office register API", path="/")


def _payload():
    return ns.payload or request.get_json(silent=True) or {}


def _ensure_user(tg_id):
    user = Users.query.filter_by(tg_id=tg_id).first()
    if user is None:
        user = Users(
            tg_id=tg_id,
            username=None,
            firstname="Telegram",
            lastname="User",
            reg_date=datetime.now(),
        )
        db.session.add(user)
        db.session.flush()
    return user


@ns.route("/categories")
class CategoriesListAPI(Resource):
    @ns.marshal_list_with(categories_modal)
    def get(self):
        return Categories.query.filter_by(is_active=True).all()

    @login_required
    @ns.expect(categories_input_modal)
    @ns.marshal_with(categories_modal)
    def post(self):
        payload = _payload()
        category = Categories(
            category_name=payload["category_name"],
            is_active=payload.get("is_active", True),
        )
        db.session.add(category)
        db.session.commit()
        return category, 201


@ns.route("/admins")
class AdminsListAPI(Resource):
    @login_required
    @ns.marshal_list_with(admin_modal)
    def get(self):
        return Admin.query.all()

    @login_required
    @ns.expect(admin_input_modal)
    @ns.marshal_with(admin_modal)
    def post(self):
        payload = _payload()
        admin = Admin(
            name=payload["name"],
            hemis_id=payload["hemis_id"],
            hemis_lavozim=payload["hemis_lavozim"],
            status=payload.get("status", "oddiy"),
            category_id=payload["category_id"],
        )
        admin.set_password(payload["password"])
        db.session.add(admin)
        db.session.commit()
        return admin, 201


@ns.route("/categories/<int:id>")
class CategoriesAPI(Resource):
    @ns.marshal_with(categories_modal)
    def get(self, id):
        category = db.session.get(Categories, id)
        if category is None:
            return {"message": "Category not found"}, 404
        return category

    @login_required
    @ns.expect(categories_input_modal)
    @ns.marshal_with(categories_modal)
    def put(self, id):
        category = db.session.get(Categories, id)
        if category is None:
            return {"message": "Category not found"}, 404
        payload = _payload()
        category.category_name = payload["category_name"]
        category.is_active = payload["is_active"]
        db.session.commit()
        return category

    @login_required
    def delete(self, id):
        category = db.session.get(Categories, id)
        if category is None:
            return {"message": "Category not found"}, 404
        db.session.delete(category)
        db.session.commit()
        return "", 204


@ns.route("/admins/<int:id>")
class AdminsAPI(Resource):
    @login_required
    @ns.marshal_with(admin_modal)
    def get(self, id):
        admin = db.session.get(Admin, id)
        if admin is None:
            return {"message": "Admin not found"}, 404
        return admin

    @login_required
    @ns.expect(admin_input_modal)
    @ns.marshal_with(admin_modal)
    def put(self, id):
        admin = db.session.get(Admin, id)
        if admin is None:
            return {"message": "Admin not found"}, 404
        payload = _payload()
        admin.name = payload["name"]
        admin.hemis_id = payload["hemis_id"]
        admin.hemis_lavozim = payload["hemis_lavozim"]
        admin.status = payload["status"]
        admin.category_id = payload["category_id"]
        db.session.commit()
        return admin

    @login_required
    def delete(self, id):
        admin = db.session.get(Admin, id)
        if admin is None:
            return {"message": "Admin not found"}, 404
        db.session.delete(admin)
        db.session.commit()
        return "", 204


@ns.route("/messages")
class MessagesListAPI(Resource):
    @login_required
    @ns.marshal_list_with(messages_modal)
    def get(self):
        return Messages.query.filter_by(category_id=current_user.category_id).all()

    @ns.expect(messages_input_modal)
    @ns.marshal_with(messages_modal)
    def post(self):
        payload = _payload()
        try:
            tg_id = int(payload.get("tg_id"))
            category_id = int(payload.get("category_id"))
        except (TypeError, ValueError):
            return {"message": "tg_id and category_id are required"}, 400

        message_text = (payload.get("message") or "").strip()
        if not message_text:
            return {"message": "message is required"}, 400
        if len(message_text) > 2000:
            return {"message": "message is too long"}, 400

        category = db.session.get(Categories, category_id)
        if category is None or not category.is_active:
            return {"message": "Category not found"}, 404

        _ensure_user(tg_id)
        message = Messages(
            tg_id=tg_id,
            category_id=category_id,
            message=message_text,
            message_date=datetime.now(),
        )
        db.session.add(message)
        db.session.commit()
        return message, 201


@ns.route("/messages/<int:id>")
class MessagesAPI(Resource):
    @login_required
    @ns.marshal_with(messages_modal)
    def get(self, id):
        message = db.session.get(Messages, id)
        if message is None:
            return {"message": "Message not found"}, 404
        if message.category_id != current_user.category_id and current_user.status != "super_admin":
            return {"message": "Forbidden"}, 403
        return message

    @login_required
    @ns.expect(messages_input_modal)
    @ns.marshal_with(messages_modal)
    def put(self, id):
        message = db.session.get(Messages, id)
        if message is None:
            return {"message": "Message not found"}, 404
        payload = _payload()
        message.tg_id = payload["tg_id"]
        message.category_id = payload["category_id"]
        message.message = payload["message"]
        db.session.commit()
        return message

    @login_required
    @ns.expect(messages_response_modal)
    @ns.marshal_with(messages_response_modal)
    def patch(self, id):
        message = db.session.get(Messages, id)
        if message is None:
            return {"message": "Message not found"}, 404
        if message.category_id != current_user.category_id and current_user.status != "super_admin":
            return {"message": "Forbidden"}, 403

        payload = _payload()
        response_text = (payload.get("response") or "").strip()
        if not response_text:
            return {"message": "response is required"}, 400

        category = db.session.get(Categories, message.category_id)
        message.response = response_text
        message.response_date = datetime.now()
        message.response_admin_id = current_user.id
        message.status = True
        db.session.commit()
        formatted = (
            f"<b>Sizning xabaringiz:</b>\n"
            f"{message.message}\n\n"
            f"<b>{category.category_name}dan javob:</b>\n"
            f"{message.response}\n\n"
            f"<i>Javob vaqti:</i> {message.response_date.strftime('%Y-%m-%d %H:%M')}"
        )
        try:
            bot.send_message(message.tg_id, formatted, parse_mode="HTML")
        except Exception as exc:
            logger.error("Failed to deliver Telegram reply for message %s: %s", message.id, exc)
        return message

    @login_required
    def delete(self, id):
        message = db.session.get(Messages, id)
        if message is None:
            return {"message": "Message not found"}, 404
        db.session.delete(message)
        db.session.commit()
        return "", 204


@ns.route("/users")
class UsersListAPI(Resource):
    @login_required
    @ns.marshal_list_with(users_modal)
    def get(self):
        return Users.query.all()

    @login_required
    @ns.expect(users_input_modal)
    @ns.marshal_with(users_modal)
    def post(self):
        payload = _payload()
        user = Users(
            tg_id=payload["tg_id"],
            username=payload.get("username"),
            firstname=payload.get("firstname"),
            lastname=payload.get("lastname"),
            reg_date=datetime.now(),
        )
        db.session.add(user)
        db.session.commit()
        return user, 201


@ns.route("/users/<int:id>")
class UsersAPI(Resource):
    @login_required
    @ns.marshal_with(users_modal)
    def get(self, id):
        user = db.session.get(Users, id)
        if user is None:
            return {"message": "User not found"}, 404
        return user

    @login_required
    @ns.expect(users_input_modal)
    @ns.marshal_with(users_modal)
    def put(self, id):
        user = db.session.get(Users, id)
        if user is None:
            return {"message": "User not found"}, 404
        payload = _payload()
        user.tg_id = payload["tg_id"]
        user.username = payload.get("username")
        user.firstname = payload.get("firstname")
        user.lastname = payload.get("lastname")
        db.session.commit()
        return user

    @login_required
    def delete(self, id):
        user = db.session.get(Users, id)
        if user is None:
            return {"message": "User not found"}, 404
        db.session.delete(user)
        db.session.commit()
        return "", 204


api.add_namespace(ns)


@main.route("/super_admin")
@login_required
def super_admin():
    if current_user.status != "super_admin":
        flash("Access denied. Super admin privileges required.")
        return redirect(url_for("main.index"))

    total_admins = Admin.query.count()
    active_admins = Admin.query.filter_by(status="oddiy").count()
    total_categories = Categories.query.count()
    total_messages = Messages.query.count()

    admins = db.session.query(Admin, Categories.category_name).join(Categories).all()

    categories = db.session.query(
        Categories,
        func.count(Messages.id).label("total_messages"),
        func.count(Messages.id).filter(Messages.response.isnot(None)).label("answered_messages"),
        func.count(Messages.id).filter(Messages.response.is_(None)).label("unanswered_messages"),
    ).outerjoin(Messages).group_by(Categories.id).all()

    return render_template(
        "super_admin.html",
        admins=admins,
        categories=categories,
        stats={
            "total_admins": total_admins,
            "active_admins": active_admins,
            "total_categories": total_categories,
            "total_messages": total_messages,
        },
    )


@main.route("/super_admin/add_admin", methods=["POST"])
@login_required
def add_admin():
    if current_user.status != "super_admin":
        return jsonify({"error": "Access denied"}), 403

    try:
        data = request.get_json() or {}

        existing_admin = Admin.query.filter_by(name=data["name"]).first()
        if existing_admin:
            return jsonify({"error": "Admin with this name already exists"}), 400

        new_admin = Admin(
            name=data["name"],
            hemis_id=data["hemis_id"],
            hemis_lavozim=data["hemis_lavozim"],
            status=data.get("status", "oddiy"),
            category_id=data["category_id"],
        )
        new_admin.set_password(data["password"])

        db.session.add(new_admin)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Admin added successfully",
            "admin": {
                "id": new_admin.id,
                "name": new_admin.name,
                "hemis_id": new_admin.hemis_id,
                "hemis_lavozim": new_admin.hemis_lavozim,
                "status": new_admin.status,
                "category_id": new_admin.category_id,
            },
        })

    except Exception as exc:
        db.session.rollback()
        logger.error("Error adding admin: %s", exc)
        return jsonify({"error": "Could not add admin"}), 500


@main.route("/super_admin/add_category", methods=["POST"])
@login_required
def add_category():
    if current_user.status != "super_admin":
        return jsonify({"error": "Access denied"}), 403

    try:
        data = request.get_json() or {}

        existing_category = Categories.query.filter_by(category_name=data["category_name"]).first()
        if existing_category:
            return jsonify({"error": "Category with this name already exists"}), 400

        new_category = Categories(
            category_name=data["category_name"],
            is_active=data.get("is_active", True),
        )

        db.session.add(new_category)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Category added successfully",
            "category": {
                "id": new_category.id,
                "category_name": new_category.category_name,
                "is_active": new_category.is_active,
            },
        })

    except Exception as exc:
        db.session.rollback()
        logger.error("Error adding category: %s", exc)
        return jsonify({"error": "Could not add category"}), 500


@main.route("/super_admin/delete_admin/<int:admin_id>", methods=["DELETE"])
@login_required
def delete_admin(admin_id):
    if current_user.status != "super_admin":
        return jsonify({"error": "Access denied"}), 403

    try:
        admin = Admin.query.get_or_404(admin_id)

        if admin.messages:
            return jsonify({"error": "Cannot delete admin with existing message responses"}), 400

        db.session.delete(admin)
        db.session.commit()

        return jsonify({"success": True, "message": "Admin deleted successfully"})

    except Exception as exc:
        db.session.rollback()
        logger.error("Error deleting admin: %s", exc)
        return jsonify({"error": "Could not delete admin"}), 500


@main.route("/super_admin/delete_category/<int:category_id>", methods=["DELETE"])
@login_required
def delete_category(category_id):
    if current_user.status != "super_admin":
        return jsonify({"error": "Access denied"}), 403

    try:
        category = Categories.query.get_or_404(category_id)

        if category.admins or category.messages:
            return jsonify({"error": "Cannot delete category with existing admins or messages"}), 400

        db.session.delete(category)
        db.session.commit()

        return jsonify({"success": True, "message": "Category deleted successfully"})

    except Exception as exc:
        db.session.rollback()
        logger.error("Error deleting category: %s", exc)
        return jsonify({"error": "Could not delete category"}), 500


@main.route("/super_admin/update_admin/<int:admin_id>", methods=["PUT"])
@login_required
def update_admin(admin_id):
    if current_user.status != "super_admin":
        return jsonify({"error": "Access denied"}), 403

    try:
        admin = Admin.query.get_or_404(admin_id)
        data = request.get_json() or {}

        if "name" in data:
            admin.name = data["name"]
        if "hemis_id" in data:
            admin.hemis_id = data["hemis_id"]
        if "hemis_lavozim" in data:
            admin.hemis_lavozim = data["hemis_lavozim"]
        if "status" in data:
            admin.status = data["status"]
        if "category_id" in data:
            admin.category_id = data["category_id"]
        if data.get("password"):
            admin.set_password(data["password"])

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Admin updated successfully",
            "admin": {
                "id": admin.id,
                "name": admin.name,
                "hemis_id": admin.hemis_id,
                "hemis_lavozim": admin.hemis_lavozim,
                "status": admin.status,
                "category_id": admin.category_id,
            },
        })

    except Exception as exc:
        db.session.rollback()
        logger.error("Error updating admin: %s", exc)
        return jsonify({"error": "Could not update admin"}), 500


@main.route("/super_admin/update_category/<int:category_id>", methods=["PUT"])
@login_required
def update_category(category_id):
    if current_user.status != "super_admin":
        return jsonify({"error": "Access denied"}), 403

    try:
        category = Categories.query.get_or_404(category_id)
        data = request.get_json() or {}

        if "category_name" in data:
            category.category_name = data["category_name"]
        if "is_active" in data:
            category.is_active = data["is_active"]

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Category updated successfully",
            "category": {
                "id": category.id,
                "category_name": category.category_name,
                "is_active": category.is_active,
            },
        })

    except Exception as exc:
        db.session.rollback()
        logger.error("Error updating category: %s", exc)
        return jsonify({"error": "Could not update category"}), 500


@main.route("/super_admin/statistics")
@login_required
def get_statistics():
    if current_user.status != "super_admin":
        return jsonify({"error": "Access denied"}), 403

    try:
        stats = {
            "total_admins": Admin.query.count(),
            "active_admins": Admin.query.filter_by(status="oddiy").count(),
            "super_admins": Admin.query.filter_by(status="super_admin").count(),
            "total_categories": Categories.query.count(),
            "active_categories": Categories.query.filter_by(is_active=True).count(),
            "total_messages": Messages.query.count(),
            "answered_messages": Messages.query.filter(Messages.response.isnot(None)).count(),
            "unanswered_messages": Messages.query.filter(Messages.response.is_(None)).count(),
            "total_users": Users.query.count(),
            "messages_today": Messages.query.filter(
                func.date(Messages.message_date) == func.date(func.now())
            ).count(),
        }

        category_stats = db.session.query(
            Categories.category_name,
            func.count(Messages.id).label("total"),
            func.count(Messages.id).filter(Messages.response.isnot(None)).label("answered"),
            func.count(Messages.id).filter(Messages.response.is_(None)).label("unanswered"),
        ).outerjoin(Messages).group_by(Categories.id, Categories.category_name).all()

        stats["category_breakdown"] = [
            {
                "category": cat.category_name,
                "total": total,
                "answered": answered,
                "unanswered": unanswered,
            }
            for cat, total, answered, unanswered in category_stats
        ]

        return jsonify(stats)

    except Exception as exc:
        logger.error("Error fetching statistics: %s", exc)
        return jsonify({"error": "Could not fetch statistics"}), 500
