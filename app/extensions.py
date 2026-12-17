from authlib.integrations.flask_client import OAuth
from flask_socketio import SocketIO
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
socketio = SocketIO(async_mode="threading", cors_allowed_origins="*", allow_upgrades=False)
oauth = OAuth()

BigIntPK = db.BigInteger().with_variant(db.Integer, "sqlite")
