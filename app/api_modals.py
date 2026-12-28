from flask_restx import fields

from .extensions import api

admin_modal = api.model("Admin", {
    "id": fields.Integer,
    "name": fields.String,
    "hemis_id": fields.Integer,
    "hemis_lavozim": fields.String,
    "status": fields.String,
    "category_id": fields.Integer,
})

categories_modal = api.model("Categories", {
    "id": fields.Integer,
    "category_name": fields.String,
    "is_active": fields.Boolean,
    "date_created": fields.DateTime,
})

messages_modal = api.model("Messages", {
    "id": fields.Integer,
    "tg_id": fields.Integer(allow_null=True),
    "category_id": fields.Integer,
    "message": fields.String,
    "status": fields.Boolean,
    "message_date": fields.DateTime,
    "response": fields.String,
    "response_date": fields.DateTime,
    "response_admin_id": fields.Integer,
})

messages_input_modal = api.model("MessagesList", {
    "tg_id": fields.Integer,
    "category_id": fields.Integer,
    "message": fields.String,
})

messages_response_modal = api.model("MessagesResponse", {
    "response": fields.String,
    "response_date": fields.DateTime,
    "status": fields.Boolean,
    "response_admin_id": fields.Integer,
})

categories_input_modal = api.model("CategoriesList", {
    "category_name": fields.String,
    "is_active": fields.Boolean,
})

admin_input_modal = api.model("AdminList", {
    "name": fields.String,
    "hemis_id": fields.Integer,
    "hemis_lavozim": fields.String,
    "status": fields.String,
    "category_id": fields.Integer,
    "password": fields.String,
})

users_modal = api.model("Users", {
    "id": fields.Integer,
    "tg_id": fields.Integer(allow_null=True),
    "username": fields.String,
    "firstname": fields.String,
    "lastname": fields.String,
    "reg_date": fields.DateTime,
})

users_input_modal = api.model("UsersList", {
    "tg_id": fields.Integer,
    "username": fields.String,
    "firstname": fields.String,
    "lastname": fields.String,
})
