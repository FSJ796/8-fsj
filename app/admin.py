# -*- coding: utf-8 -*-
"""后台：审核台、举报处置、物品下架/恢复、用户封禁。"""

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from . import constants, services, state
from .auth import admin_required
from .db import get_db

bp = Blueprint("admin", __name__, url_prefix="/admin")


def _back(default_tab="reports"):
    target = request.form.get("next", "")
    if target.startswith("/") and not target.startswith("//"):
        return redirect(target)
    return redirect(url_for("admin.review", tab=default_tab))


def _raw_item(item_id):
    item = get_db().execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if item is None:
        abort(404)
    return item


@bp.route("/review")
@admin_required
def review():
    conn = get_db()
    tab = request.args.get("tab", "reports")
    if tab not in ("reports", "items", "users"):
        tab = "reports"
    reports = conn.execute(
        "SELECT r.*, i.title AS item_title, i.category, i.campus, i.status AS item_status,"
        " u.name AS reporter_name FROM reports r"
        " JOIN items i ON i.id = r.item_id JOIN users u ON u.id = r.reporter_id"
        " WHERE r.status = 'pending' ORDER BY r.created_at DESC"
    ).fetchall()
    items_rows = conn.execute(
        "SELECT i.*, u.name AS owner_name FROM items i JOIN users u ON u.id = i.user_id"
        " ORDER BY i.created_at DESC, i.id DESC LIMIT 30"
    ).fetchall()
    users_rows = conn.execute(
        "SELECT u.*, (SELECT COUNT(*) FROM items i WHERE i.user_id = u.id) AS item_count"
        " FROM users u ORDER BY u.role ASC, u.id ASC"
    ).fetchall()
    audit = conn.execute(
        "SELECT a.*, u.name AS actor_name FROM audit_logs a LEFT JOIN users u ON u.id = a.actor_id"
        " ORDER BY a.id DESC LIMIT 12"
    ).fetchall()
    handled_reports = conn.execute(
        "SELECT r.*, i.title AS item_title FROM reports r JOIN items i ON i.id = r.item_id"
        " WHERE r.status <> 'pending' ORDER BY r.handled_at DESC LIMIT 8"
    ).fetchall()
    return render_template(
        "admin/review.html",
        tab=tab,
        reports=reports,
        handled_reports=handled_reports,
        items=items_rows,
        users=users_rows,
        audit=audit,
    )


@bp.route("/reports/<int:report_id>/handle", methods=("POST",))
@admin_required
def handle_report(report_id):
    conn = get_db()
    report = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if report is None:
        abort(404)
    item = _raw_item(report["item_id"])
    action = request.form.get("action", "")
    note = request.form.get("note", "").strip()
    if action not in ("remove", "dismiss"):
        flash("未知的处置动作", "error")
        return _back()
    if len(note) < 2:
        flash("请填写处置意见（至少 2 个字）", "error")
        return _back()
    try:
        services.handle_report(conn, report, item, g.user["id"], action, note)
        flash("已下架该物品" if action == "remove" else "已驳回该举报", "success")
    except state.TransitionError:
        flash("该举报已处理或物品状态已变化，请刷新查看", "error")
    return _back()


@bp.route("/items/<int:item_id>/remove", methods=("POST",))
@admin_required
def remove_item(item_id):
    item = _raw_item(item_id)
    note = request.form.get("note", "").strip()
    try:
        services.remove_item(get_db(), item, g.user["id"], note)
        flash("物品已下架", "success")
    except state.TransitionError:
        flash("该物品当前状态不允许下架", "error")
    return _back()


@bp.route("/items/<int:item_id>/restore", methods=("POST",))
@admin_required
def restore_item(item_id):
    item = _raw_item(item_id)
    try:
        target = services.restore_item(get_db(), item, g.user["id"])
        flash("已恢复为「{}」".format(constants.ITEM_STATUS.get(target, target)), "success")
    except state.TransitionError:
        flash("只有已下架的物品可以恢复", "error")
    return _back()


@bp.route("/users/<int:user_id>/toggle", methods=("POST",))
@admin_required
def toggle_user(user_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        abort(404)
    if user["id"] == g.user["id"]:
        flash("不能对自己执行封禁或解封", "error")
        return _back("users")
    action = request.form.get("action", "")
    if action not in ("ban", "unban"):
        flash("未知的用户操作", "error")
        return _back("users")
    try:
        services.set_user_status(conn, user, g.user["id"], action)
        flash("已封禁该用户，其进行中的信息一并下架" if action == "ban" else "已解封该用户", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return _back("users")
