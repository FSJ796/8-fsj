# -*- coding: utf-8 -*-
"""注册、登录、退出，以及登录/管理员权限装饰器。"""

import functools

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db
from .utils import now_str

bp = Blueprint("auth", __name__)


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("请先登录后再操作", "error")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("请先登录后再操作", "error")
            return redirect(url_for("auth.login", next=request.path))
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def _safe_next(raw):
    """只允许站内相对路径，避免开放重定向。"""
    if raw and raw.startswith("/") and not raw.startswith("//"):
        return raw
    return None


@bp.route("/register", methods=("GET", "POST"))
def register():
    form = request.form
    if request.method == "POST":
        student_no = form.get("student_no", "").strip()
        name = form.get("name", "").strip()
        password = form.get("password", "")
        password2 = form.get("password2", "")
        error = None
        if not student_no.isalnum() or not 4 <= len(student_no) <= 20:
            error = "学号需为 4–20 位字母或数字"
        elif not 2 <= len(name) <= 20:
            error = "姓名需 2–20 个字"
        elif len(password) < 6:
            error = "密码至少 6 位"
        elif password != password2:
            error = "两次输入的密码不一致"
        if error is None:
            conn = get_db()
            if conn.execute("SELECT 1 FROM users WHERE student_no = ?", (student_no,)).fetchone():
                error = "该学号已注册，请直接登录"
            else:
                with conn:
                    conn.execute(
                        "INSERT INTO users (student_no, name, password_hash, role, status, created_at)"
                        " VALUES (?, ?, ?, 'student', 'active', ?)",
                        (student_no, name, generate_password_hash(password), now_str()),
                    )
                flash("注册成功，请使用学号登录", "success")
                return redirect(url_for("auth.login"))
        flash(error, "error")
        return render_template("auth/register.html", form=form), 400
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=("GET", "POST"))
def login():
    form = request.form
    next_url = _safe_next(request.args.get("next"))
    if request.method == "POST":
        student_no = form.get("student_no", "").strip()
        password = form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE student_no = ?", (student_no,)).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("学号或密码不正确", "error")
            return render_template("auth/login.html", form=form, next_url=next_url), 400
        if user["status"] == "banned":
            flash("账号已被封禁，如有疑问请联系管理员", "error")
            return render_template("auth/login.html", form=form, next_url=next_url), 403
        session.clear()
        session["user_id"] = user["id"]
        flash("欢迎回来，{}".format(user["name"]), "success")
        return redirect(next_url or url_for("items.index"))
    return render_template("auth/login.html", form=form, next_url=next_url)


@bp.route("/logout", methods=("POST",))
def logout():
    session.clear()
    flash("已退出登录", "info")
    return redirect(url_for("items.index"))
