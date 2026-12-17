import importlib
from pathlib import Path
from urllib.parse import urlparse
from flask import Flask, g, jsonify, redirect, request, url_for
from werkzeug.middleware.proxy_fix import ProxyFix
from app.config import build_config_dict
from app.extensions import db, socketio
from app.services.auth_service import (
    attach_guest_cookie_if_needed,
    get_active_theme_id,
    load_current_identity,
)
from app.services.notification_service import get_unread_count
from app.services.oauth_service import is_google_oauth_configured, register_oauth_clients
from app.utils.themes import BRAND_NAME, BRAND_TAGLINE, THEMES, format_vn_time, resolve_avatar, resolve_theme


def create_app(skip_bootstrap=False):
    project_root = Path(__file__).resolve().parent.parent

    flask_app = Flask(
        __name__,
        template_folder=str(project_root / "templates"),
        static_folder=str(project_root / "static"),
    )
    flask_app.config.update(build_config_dict())
    flask_app.wsgi_app = ProxyFix(flask_app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    db.init_app(flask_app)
    socketio.init_app(flask_app)
    register_oauth_clients(flask_app)

    importlib.import_module("app.models")

    if not skip_bootstrap and flask_app.config.get("AUTO_SYNC_BANKS"):
        try:
            from app.services.bootstrap import bootstrap_all
            bootstrap_all(flask_app, force_sync_banks=False)
        except Exception as exc:
            flask_app.logger.warning("Bootstrap skipped during startup: %s", exc)

    from app.blueprints.admin import admin_bp
    from app.blueprints.auth import auth_bp
    from app.blueprints.evaluations import evaluations_bp
    from app.blueprints.live import live_bp
    from app.blueprints.main import main_bp
    from app.blueprints.notifications import notif_bp
    from app.blueprints.quiz import quiz_bp
    from app.blueprints.schedules import schedules_bp

    flask_app.register_blueprint(main_bp)
    flask_app.register_blueprint(auth_bp)
    flask_app.register_blueprint(notif_bp)
    flask_app.register_blueprint(quiz_bp)
    flask_app.register_blueprint(live_bp)
    flask_app.register_blueprint(schedules_bp)
    flask_app.register_blueprint(evaluations_bp)
    flask_app.register_blueprint(admin_bp)

    @flask_app.template_filter("vn_time")
    def vn_time_filter(dt, fmt="%H:%M · %d/%m/%Y"):
        return format_vn_time(dt, fmt)

    @flask_app.before_request
    def before_every_request():
        load_current_identity()
        if request.method in ("POST", "PUT", "DELETE", "PATCH") and not flask_app.config.get("TESTING"):
            origin = request.headers.get("Origin")
            if origin:
                parsed = urlparse(origin)
                if parsed.netloc and parsed.netloc.lower() != request.host.lower():
                    return jsonify({"ok": False, "error": "Yêu cầu không hợp lệ (khác nguồn gốc)."}), 403

    @flask_app.after_request
    def after_every_request(response):
        return attach_guest_cookie_if_needed(response)

    @flask_app.context_processor
    def inject_global_context():
        from app.models.bank import Category, Question
        vendor_dir = project_root / "static" / "vendor"
        active_theme_id = get_active_theme_id()
        active_theme = resolve_theme(active_theme_id)
        avatar_info = resolve_avatar(g.current_user.avatar_seed if g.current_user else "fox")
        display_name = ""
        if g.current_user:
            display_name = g.current_user.display_name
        elif g.current_guest:
            display_name = g.current_guest.display_name
        try:
            bank_q_count = Question.query.filter_by(is_active=True).count()
            bank_c_count = Category.query.count()
        except Exception:
            bank_q_count = 0
            bank_c_count = 0
        return {
            "brand_name": BRAND_NAME,
            "brand_tagline": BRAND_TAGLINE,
            "current_user": g.current_user,
            "current_guest": g.current_guest,
            "current_display_name": display_name,
            "current_avatar": avatar_info,
            "active_theme": active_theme,
            "all_themes": THEMES,
            "bank_question_count": bank_q_count,
            "bank_category_count": bank_c_count,
            "db_backend": flask_app.config.get("DB_BACKEND", "mysql"),
            "unread_notifications_count": get_unread_count(user=g.current_user, guest=g.current_guest),
            "google_oauth_enabled": is_google_oauth_configured(flask_app),
            "vendor_assets": {
                "bootstrap_css": (vendor_dir / "bootstrap" / "bootstrap.min.css").exists(),
                "bootstrap_js": (vendor_dir / "bootstrap" / "bootstrap.bundle.min.js").exists(),
                "bootstrap_icons": (vendor_dir / "bootstrap-icons" / "bootstrap-icons.min.css").exists(),
                "font_css": (vendor_dir / "fonts" / "be-vietnam-pro.css").exists(),
                "socketio_js": (vendor_dir / "socketio" / "socket.io.min.js").exists(),
                "chartjs": (vendor_dir / "chartjs" / "chart.umd.min.js").exists(),
                "html2canvas": (vendor_dir / "html2canvas" / "html2canvas.min.js").exists(),
            },
        }

    @flask_app.route("/favicon.ico")
    def favicon():
        return redirect(url_for("static", filename="img/favicon.svg"))

    @flask_app.route("/api/health")
    def api_health():
        from app.models.bank import Category, Question
        from app.models.system import AIApiKey
        payload = {
            "status": "ok",
            "brand": BRAND_NAME,
            "active_questions": Question.query.filter_by(is_active=True).count(),
            "categories": Category.query.count(),
        }
        if flask_app.config.get("TESTING") or (g.current_user and g.current_user.is_admin()):
            payload["db_backend"] = flask_app.config.get("DB_BACKEND", "unknown")
            payload["groq_keys"] = AIApiKey.query.filter_by(is_active=True).count()
        return jsonify(payload)

    return flask_app
