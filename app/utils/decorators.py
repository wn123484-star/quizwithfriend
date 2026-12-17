from functools import wraps
from flask import flash, g, jsonify, redirect, request, url_for


def _wants_json():
    return request.path.startswith("/api/") or request.is_json


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not g.current_user:
            if _wants_json():
                return jsonify({"ok": False, "error": "Vui lòng đăng nhập để tiếp tục."}), 401
            flash("Vui lòng đăng nhập để sử dụng tính năng này.", "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        return fn(*args, **kwargs)
    return wrapper


def identity_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not g.current_user and not g.current_guest:
            if _wants_json():
                return jsonify({"ok": False, "error": "Vui lòng nhập tên hiển thị hoặc đăng nhập trước."}), 401
            flash("Hãy nhập tên hiển thị nhanh hoặc đăng nhập để bắt đầu nhé.", "info")
            return redirect(url_for("main.home", next=request.full_path))
        return fn(*args, **kwargs)
    return wrapper


def staff_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not g.current_user or not g.current_user.is_staff():
            if _wants_json():
                return jsonify({"ok": False, "error": "Bạn không có quyền truy cập khu vực này."}), 403
            flash("Bạn không có quyền truy cập trang điều phối.", "danger")
            return redirect(url_for("main.home"))
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not g.current_user or not g.current_user.is_admin():
            if _wants_json():
                return jsonify({"ok": False, "error": "Chỉ quản trị viên mới có quyền thực hiện thao tác này."}), 403
            flash("Khu vực này chỉ dành cho quản trị viên.", "danger")
            return redirect(url_for("main.home"))
        return fn(*args, **kwargs)
    return wrapper
