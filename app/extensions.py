from flask_sqlalchemy import SQLAlchemy
from flask_restx import Api
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

db = SQLAlchemy()
api = Api(doc="/docs", prefix="/api", title="Office Register API", version="1.0")
login_manager = LoginManager()
csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address, default_limits=["60 per minute"])
