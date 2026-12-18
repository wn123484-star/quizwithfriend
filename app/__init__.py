import importlib
from pathlib import Path
from urllib.parse import urlparse
from flask import Flask, g, jsonify, redirect, render_template, request, url_for
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from app.config import build_config_dict
from app.extensions import db, socketio
from app.services.auth_service import (
    attach_guest_cookie_if_needed,
    get_active_theme_id,
    load_current_identity,
    record_site_visitor,
)
from app.services.notification_service import get_unread_count
from app.services.oauth_service import is_google_oauth_configured, register_oauth_clients
from app.utils.themes import BRAND_NAME, BRAND_TAGLINE, THEMES, format_vn_time, resolve_avatar, resolve_theme

ERROR_CATALOG = {
    400: {
        "badge": "Yêu cầu chưa hợp lệ",
        "title": "Dữ liệu gửi lên chưa đúng định dạng",
        "desc": "Một số thông tin trong yêu cầu vừa rồi không thể xử lý. Bạn hãy tải lại trang hoặc thử thao tác lại nhé.",
        "icon": "bi-exclamation-circle",
    },
    403: {
        "badge": "Giới hạn quyền truy cập",
        "title": "Bạn chưa có quyền mở nội dung này",
        "desc": "Khu vực này chỉ dành cho tài khoản được cấp phép hoặc phiên làm việc hợp lệ. Hãy đăng nhập đúng tài khoản rồi thử lại.",
        "icon": "bi-shield-lock",
    },
    404: {
        "badge": "Không tìm thấy trang",
        "title": "Liên kết này không còn tồn tại",
        "desc": "Trang bạn đang tìm có thể đã bị di chuyển, nhập sai địa chỉ hoặc mã phòng đã khép lại. Hãy quay về trang chủ để tiếp tục.",
        "icon": "bi-compass",
    },
    405: {
        "badge": "Phương thức không hỗ trợ",
        "title": "Thao tác không được phép trên đường dẫn này",
        "desc": "Yêu cầu vừa gửi không đúng phương thức truy cập. Hãy tải lại trang hoặc quay về trang chủ.",
        "icon": "bi-slash-circle",
    },
    429: {
        "badge": "Thao tác quá nhanh",
        "title": "Hệ thống đang tạm giãn nhịp yêu cầu",
        "desc": "Bạn vừa gửi khá nhiều yêu cầu liên tiếp. Vui lòng đợi vài giây rồi bấm Tải lại trang nhé.",
        "icon": "bi-hourglass-split",
    },
    500: {
        "badge": "Gián đoạn tạm thời",
        "title": "Hệ thống đang gặp sự cố nhỏ",
        "desc": "Rất tiếc vì sự bất tiện này. Sự cố đã được ghi nhận — bạn hãy thử tải lại trang sau giây lát.",
        "icon": "bi-wrench-adjustable-circle",
    },
}


def _wants_json_response():
    if request.path.startswith("/api/") or request.path.startswith("/admin/api/"):
        return True
    if request.is_json:
        return True
    best = request.accept_mimetypes.best_match(["application/json", "text/html"])
    return best == "application/json" and request.accept_mimetypes[best] > request.accept_mimetypes["text/html"]


def _render_error_response(status_code):
    info = ERROR_CATALOG.get(
        status_code,
        {
            "badge": f"Mã lỗi {status_code}",
            "title": "Đã xảy ra lỗi trong quá trình xử lý",
            "desc": "Vui lòng tải lại trang hoặc quay về trang chủ để tiếp tục trải nghiệm.",
            "icon": "bi-exclamation-triangle",
        },
    )
    if _wants_json_response():
        return jsonify({"ok": False, "code": status_code, "error": info["title"]}), status_code
    return (
        render_template(
            "errors/error.html",
            error_code=status_code,
            error_badge=info["badge"],
            error_title=info["title"],
            error_desc=info["desc"],
            error_icon=info["icon"],
            request_path=request.path[:120],
        ),
        status_code,
    )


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
        record_site_visitor()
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
        try:
            active_theme_id = get_active_theme_id()
        except Exception:
            active_theme_id = "sage"
        active_theme = resolve_theme(active_theme_id)
        cur_user = getattr(g, "current_user", None)
        cur_guest = getattr(g, "current_guest", None)
        avatar_info = resolve_avatar(cur_user.avatar_seed if cur_user else "fox")
        display_name = ""
        if cur_user:
            display_name = cur_user.display_name
        elif cur_guest:
            display_name = cur_guest.display_name
        try:
            bank_q_count = Question.query.filter_by(is_active=True).count()
            bank_c_count = Category.query.count()
            unread_cnt = get_unread_count(user=cur_user, guest=cur_guest)
        except Exception:
            bank_q_count = 0
            bank_c_count = 0
            unread_cnt = 0
        return {
            "brand_name": BRAND_NAME,
            "brand_tagline": BRAND_TAGLINE,
            "current_user": cur_user,
            "current_guest": cur_guest,
            "current_display_name": display_name,
            "current_avatar": avatar_info,
            "active_theme": active_theme,
            "all_themes": THEMES,
            "bank_question_count": bank_q_count,
            "bank_category_count": bank_c_count,
            "db_backend": flask_app.config.get("DB_BACKEND", "mysql"),
            "unread_notifications_count": unread_cnt,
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

    @flask_app.errorhandler(HTTPException)
    def handle_http_exception(exc):
        return _render_error_response(exc.code or 500)

    @flask_app.errorhandler(Exception)
    def handle_unexpected_exception(exc):
        flask_app.logger.exception("Unhandled exception on %s: %s", request.path, exc)
        try:
            db.session.rollback()
        except Exception:
            pass
        return _render_error_response(500)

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
