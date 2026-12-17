import json
from urllib.parse import urlparse
from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for
from app.extensions import db, oauth
from app.models.user import OAuthAccount, User
from app.services.auth_service import (
    generate_unique_username,
    get_or_create_guest_session,
    log_audit,
    login_user_session,
    logout_user_session,
    validate_username,
)
from app.services.notification_service import create_notification
from app.services.oauth_service import is_google_oauth_configured
from app.utils.decorators import login_required
from app.utils.themes import AVATAR_MAP, AVATAR_PRESETS, BRAND_NAME, THEME_MAP, THEMES

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _safe_next_url(default_endpoint="main.home"):
    raw = request.args.get("next") or request.form.get("next") or ""
    if raw:
        parsed = urlparse(raw)
        if not parsed.netloc and raw.startswith("/"):
            return raw
    return url_for(default_endpoint)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if g.current_user:
        return redirect(url_for("main.home"))

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip().lower()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"

        if not identifier or not password:
            flash("Vui lòng nhập đầy đủ tài khoản và mật khẩu.", "warning")
            return render_template("auth/login.html", google_enabled=is_google_oauth_configured())

        user = User.query.filter((User.username == identifier) | (User.email == identifier)).first()
        if not user or not user.check_password(password):
            flash("Tài khoản hoặc mật khẩu chưa chính xác.", "danger")
            return render_template("auth/login.html", google_enabled=is_google_oauth_configured(), identifier=identifier)

        if not user.is_active:
            flash("Tài khoản này đang tạm khóa. Vui lòng liên hệ quản trị viên.", "danger")
            return render_template("auth/login.html", google_enabled=is_google_oauth_configured())

        merged = login_user_session(user, remember=remember)
        log_audit("auth_login", "user", user.id, json.dumps({"method": "password", "merged_guest_attempts": merged}))
        if merged > 0:
            flash(f"Chào mừng {user.display_name}. Đã đồng bộ {merged} lượt chơi trước đó vào tài khoản.", "success")
        else:
            flash(f"Chào mừng {user.display_name} quay trở lại.", "success")
        return redirect(_safe_next_url())

    return render_template("auth/login.html", google_enabled=is_google_oauth_configured())


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if g.current_user:
        return redirect(url_for("main.home"))

    prefill_name = g.current_guest.display_name if g.current_guest else ""

    if request.method == "POST":
        display_name = request.form.get("display_name", "").strip()[:64]
        raw_username = request.form.get("username", "").strip().lower()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        avatar_seed = request.form.get("avatar_seed", "fox").strip()
        theme_id = request.form.get("theme_id", "sage").strip()

        form_ctx = {
            "display_name": display_name,
            "username": raw_username,
            "email": email,
            "avatar_seed": avatar_seed,
            "theme_id": theme_id,
        }

        if not display_name or len(display_name) < 2:
            flash("Tên hiển thị cần ít nhất 2 ký tự.", "warning")
            return render_template("auth/register.html", google_enabled=is_google_oauth_configured(), avatar_presets=AVATAR_PRESETS, themes=THEMES, **form_ctx)

        username, err = validate_username(raw_username)
        if err:
            flash(err, "warning")
            return render_template("auth/register.html", google_enabled=is_google_oauth_configured(), avatar_presets=AVATAR_PRESETS, themes=THEMES, **form_ctx)

        if not email or "@" not in email or "." not in email:
            flash("Địa chỉ email chưa hợp lệ.", "warning")
            return render_template("auth/register.html", google_enabled=is_google_oauth_configured(), avatar_presets=AVATAR_PRESETS, themes=THEMES, **form_ctx)

        if len(password) < 6:
            flash("Mật khẩu cần tối thiểu 6 ký tự.", "warning")
            return render_template("auth/register.html", google_enabled=is_google_oauth_configured(), avatar_presets=AVATAR_PRESETS, themes=THEMES, **form_ctx)

        if password != confirm_password:
            flash("Mật khẩu xác nhận chưa trùng khớp.", "warning")
            return render_template("auth/register.html", google_enabled=is_google_oauth_configured(), avatar_presets=AVATAR_PRESETS, themes=THEMES, **form_ctx)

        if User.query.filter_by(username=username).first():
            flash("Tên định danh này đã có người dùng. Hãy chọn tên khác.", "warning")
            return render_template("auth/register.html", google_enabled=is_google_oauth_configured(), avatar_presets=AVATAR_PRESETS, themes=THEMES, **form_ctx)

        if User.query.filter_by(email=email).first():
            flash("Email này đã được đăng ký. Bạn có thể đăng nhập ngay.", "warning")
            return render_template("auth/register.html", google_enabled=is_google_oauth_configured(), avatar_presets=AVATAR_PRESETS, themes=THEMES, **form_ctx)

        user = User(
            username=username,
            email=email,
            display_name=display_name,
            avatar_seed=avatar_seed if avatar_seed in AVATAR_MAP else "fox",
            theme_id=theme_id if theme_id in THEME_MAP else "sage",
            role="user",
            is_active=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        merged = login_user_session(user, remember=True)
        create_notification(
            title=f"Chào mừng đến với {BRAND_NAME}",
            body="Tài khoản đã sẵn sàng. Bắt đầu tạo mã kết nối, mở phòng cùng làm hoặc đặt lịch hẹn tương lai.",
            notif_type="welcome",
            target_url=url_for("main.home"),
            user_id=user.id,
        )
        log_audit("auth_register", "user", user.id, json.dumps({"merged_guest_attempts": merged}))
        if merged > 0:
            flash(f"Tạo tài khoản thành công và đã gộp {merged} lượt chơi trước đó.", "success")
        else:
            flash("Tạo tài khoản thành công.", "success")
        return redirect(_safe_next_url())

    return render_template(
        "auth/register.html",
        google_enabled=is_google_oauth_configured(),
        avatar_presets=AVATAR_PRESETS,
        themes=THEMES,
        display_name=prefill_name,
    )


@auth_bp.route("/guest", methods=["POST"])
def guest_enter():
    if request.is_json:
        data = request.get_json(silent=True) or {}
        name = data.get("display_name", "").strip()
        theme_id = data.get("theme_id", "").strip() or None
        if len(name) < 1:
            return jsonify({"ok": False, "error": "Hãy nhập tên hiển thị của bạn."}), 400
        guest = get_or_create_guest_session(name, theme_id=theme_id)
        return jsonify({"ok": True, "display_name": guest.display_name, "theme_id": guest.theme_id})

    name = request.form.get("display_name", "").strip()
    if len(name) < 1:
        flash("Hãy nhập tên hiển thị để bắt đầu.", "warning")
        return redirect(url_for("main.home"))

    guest = get_or_create_guest_session(name)
    flash(f"Xin chào {guest.display_name}. Bạn đã sẵn sàng khám phá.", "success")
    return redirect(_safe_next_url())


@auth_bp.route("/google/login")
def google_login():
    if not is_google_oauth_configured():
        flash("Tính năng đăng nhập Google hiện chưa được kích hoạt.", "warning")
        return redirect(url_for("auth.login"))
    session.pop("oauth_link_user_id", None)
    redirect_uri = current_app.config.get("GOOGLE_REDIRECT_URI") or url_for("auth.google_callback", _external=True)
    return oauth.google.authorize_redirect(redirect_uri)


@auth_bp.route("/google/link")
@login_required
def google_link():
    if not is_google_oauth_configured():
        flash("Tính năng liên kết Google hiện chưa được kích hoạt.", "warning")
        return redirect(url_for("auth.profile"))
    session["oauth_link_user_id"] = int(g.current_user.id)
    redirect_uri = current_app.config.get("GOOGLE_REDIRECT_URI") or url_for("auth.google_callback", _external=True)
    return oauth.google.authorize_redirect(redirect_uri)


@auth_bp.route("/google/unlink", methods=["POST"])
@login_required
def google_unlink():
    user = g.current_user
    if not user.password_hash:
        flash("Hãy đặt mật khẩu trước khi hủy liên kết Google để tránh mất quyền truy cập tài khoản.", "warning")
        return redirect(url_for("auth.profile"))
    oauth_link = user.oauth_accounts.filter_by(provider="google").first()
    if oauth_link:
        db.session.delete(oauth_link)
        db.session.commit()
        log_audit("auth_google_unlink", "user", user.id)
        flash("Đã hủy liên kết tài khoản Google.", "info")
    return redirect(url_for("auth.profile"))


@auth_bp.route("/google/callback")
def google_callback():
    link_user_id = session.pop("oauth_link_user_id", None)
    if not is_google_oauth_configured():
        flash("Đăng nhập Google hiện chưa được kích hoạt.", "warning")
        return redirect(url_for("auth.profile" if link_user_id else "auth.login"))
    try:
        token = oauth.google.authorize_access_token()
        userinfo = token.get("userinfo")
        if not userinfo:
            userinfo = oauth.google.userinfo()
    except Exception:
        flash("Không thể xác thực với Google lúc này. Vui lòng thử lại.", "danger")
        return redirect(url_for("auth.profile" if link_user_id else "auth.login"))

    google_sub = str(userinfo.get("sub") or "").strip()
    email = str(userinfo.get("email") or "").strip().lower()
    full_name = str(userinfo.get("name") or email.split("@")[0] or "Người dùng Google").strip()[:64]

    if not google_sub or not email:
        flash("Không lấy được thông tin email từ tài khoản Google.", "danger")
        return redirect(url_for("auth.profile" if link_user_id else "auth.login"))

    if link_user_id and g.current_user and int(g.current_user.id) == int(link_user_id):
        existing_link = OAuthAccount.query.filter_by(provider="google", provider_user_id=google_sub).first()
        if existing_link and existing_link.user_id != g.current_user.id:
            flash("Tài khoản Google này đã được liên kết với một tài khoản khác.", "danger")
            return redirect(url_for("auth.profile"))
        if not existing_link:
            db.session.add(
                OAuthAccount(
                    user_id=g.current_user.id,
                    provider="google",
                    provider_user_id=google_sub,
                    email=email,
                )
            )
            db.session.commit()
            log_audit("auth_google_link", "user", g.current_user.id, json.dumps({"email": email}))
        flash("Đã liên kết tài khoản Google thành công.", "success")
        return redirect(url_for("auth.profile"))

    oauth_link = OAuthAccount.query.filter_by(provider="google", provider_user_id=google_sub).first()
    user = None
    if oauth_link:
        user = db.session.get(User, oauth_link.user_id)
    else:
        user = User.query.filter_by(email=email).first()
        if user is None:
            username = generate_unique_username(email.split("@")[0] or full_name)
            user = User(
                username=username,
                email=email,
                display_name=full_name,
                avatar_seed="otter",
                theme_id="sage",
                role="user",
                is_active=True,
            )
            db.session.add(user)
            db.session.flush()
        db.session.add(
            OAuthAccount(
                user_id=user.id,
                provider="google",
                provider_user_id=google_sub,
                email=email,
            )
        )
        db.session.commit()

    if not user or not user.is_active:
        flash("Tài khoản này đang tạm khóa.", "danger")
        return redirect(url_for("auth.login"))

    merged = login_user_session(user, remember=True)
    log_audit("auth_google_login", "user", user.id, json.dumps({"merged_guest_attempts": merged}))
    if merged > 0:
        flash(f"Đăng nhập Google thành công. Đã lưu {merged} lượt chơi trước đó vào tài khoản.", "success")
    else:
        flash(f"Chào mừng {user.display_name}.", "success")
    return redirect(url_for("main.home"))


@auth_bp.route("/logout", methods=["POST"])
def logout():
    if g.current_user:
        log_audit("auth_logout", "user", g.current_user.id)
    logout_user_session()
    flash("Bạn đã đăng xuất an toàn.", "info")
    return redirect(url_for("main.home"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = g.current_user
    if request.method == "POST":
        action = request.form.get("action", "profile")
        if action == "profile":
            display_name = request.form.get("display_name", "").strip()[:64]
            avatar_seed = request.form.get("avatar_seed", user.avatar_seed).strip()
            theme_id = request.form.get("theme_id", user.theme_id).strip()
            if len(display_name) < 2:
                flash("Tên hiển thị cần ít nhất 2 ký tự.", "warning")
            else:
                user.display_name = display_name
                if avatar_seed in AVATAR_MAP:
                    user.avatar_seed = avatar_seed
                if theme_id in THEME_MAP:
                    user.theme_id = theme_id
                db.session.commit()
                flash("Đã cập nhật hồ sơ cá nhân.", "success")
        elif action == "password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")
            if user.password_hash and not user.check_password(current_pw):
                flash("Mật khẩu hiện tại chưa đúng.", "danger")
            elif len(new_pw) < 6:
                flash("Mật khẩu mới cần tối thiểu 6 ký tự.", "warning")
            elif new_pw != confirm_pw:
                flash("Mật khẩu xác nhận chưa trùng khớp.", "warning")
            else:
                user.set_password(new_pw)
                db.session.commit()
                log_audit("auth_change_password", "user", user.id)
                flash("Đã cập nhật mật khẩu thành công.", "success")
        return redirect(url_for("auth.profile"))

    google_account = user.oauth_accounts.filter_by(provider="google").first()
    return render_template(
        "auth/profile.html",
        avatar_presets=AVATAR_PRESETS,
        themes=THEMES,
        linked_google=google_account is not None,
        google_email=google_account.email if google_account else "",
        google_enabled=is_google_oauth_configured(),
        has_password=bool(user.password_hash),
    )
