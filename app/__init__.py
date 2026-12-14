# -*- coding: utf-8 -*-
"""应用工厂：配置、CSRF、会话用户加载、错误页与模板全局。"""

import os
import secrets

from flask import Flask, abort, flash, g, render_template, request, session

from . import constants, db, utils


def create_app(test_config=None):
    app = Flask(__name__)
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-secret-key-change-in-production"),
        DATABASE=os.path.join(project_root, "instance", "lostfound.sqlite3"),
        UPLOAD_DIR=os.path.join(app.static_folder, "uploads"),
        ITEMS_PER_PAGE=9,
        MAX_CONTENT_LENGTH=4 * 1024 * 1024,
        CSRF_ENABLED=True,
    )
    if test_config is not None:
        app.config.update(test_config)

    os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)

    db.init_app(app)

    from . import admin, auth, claims, items, me, stats

    app.register_blueprint(auth.bp)
    app.register_blueprint(items.bp)
    app.register_blueprint(claims.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(me.bp)
    app.register_blueprint(stats.bp)

    app.before_request(_load_logged_in_user)
    app.before_request(_csrf_protect)

    @app.context_processor
    def inject_globals():
        return {
            "today": utils.today_str(),
            "csrf_token": _csrf_token,
            "KINDS": constants.KINDS,
            "CATEGORIES": constants.CATEGORIES,
            "CAMPUSES": constants.CAMPUSES,
            "ITEM_STATUS": constants.ITEM_STATUS,
            "CLAIM_STATUS": constants.CLAIM_STATUS,
            "REPORT_STATUS": constants.REPORT_STATUS,
            "REPORT_REASONS": constants.REPORT_REASONS,
            "STATUS_CLASS": constants.STATUS_CLASS,
            "CATEGORY_ICON": constants.CATEGORY_ICON,
            "STATUS_COLOR": constants.STATUS_COLOR,
        }

    app.jinja_env.filters["dt"] = utils.fmt_dt

    @app.errorhandler(400)
    def bad_request(error):
        return _render_error(400, getattr(error, "description", "请求参数有误"), "返回上一页")

    @app.errorhandler(403)
    def forbidden(error):
        return _render_error(403, "没有权限执行该操作", "请用有权限的账号登录后重试")

    @app.errorhandler(404)
    def not_found(error):
        return _render_error(404, "页面或记录不存在，可能已被下架或删除", "检查链接是否正确")

    @app.errorhandler(413)
    def too_large(error):
        return _render_error(413, "上传文件超过 4MB 限制", "压缩图片后重新提交")

    @app.errorhandler(500)
    def server_error(error):
        return _render_error(500, "服务器内部错误，请稍后重试", "如果反复出现请联系管理员")

    return app


def _render_error(code, message, hint):
    html = render_template("errors/error.html", code=code, message=message, hint=hint)
    return html, code


def _csrf_token():
    token = session.get("_csrf")
    if not token:
        token = secrets.token_hex(16)
        session["_csrf"] = token
    return token


def _csrf_protect():
    from flask import current_app

    if not current_app.config.get("CSRF_ENABLED", True):
        return None
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        expected = session.get("_csrf")
        sent = request.form.get("_csrf") or request.headers.get("X-CSRF-Token")
        if not expected or not sent or not secrets.compare_digest(expected, sent):
            abort(400, description="表单校验失败（CSRF），请刷新页面后重试")
    return None


def _load_logged_in_user():
    user_id = session.get("user_id")
    g.user = None
    if user_id is None:
        return None
    row = db.get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        session.clear()
        return None
    if row["status"] == "banned":
        session.clear()
        flash("账号已被封禁，如有疑问请联系管理员", "error")
        return None
    g.user = row
    return None
