from flask import current_app
from app.extensions import oauth


def is_google_oauth_configured(app=None):
    cfg = (app or current_app).config
    return bool(cfg.get("GOOGLE_CLIENT_ID") and cfg.get("GOOGLE_CLIENT_SECRET"))


def register_oauth_clients(app):
    oauth.init_app(app)
    if is_google_oauth_configured(app):
        oauth.register(
            name="google",
            client_id=app.config["GOOGLE_CLIENT_ID"],
            client_secret=app.config["GOOGLE_CLIENT_SECRET"],
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )
