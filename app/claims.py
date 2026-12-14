# -*- coding: utf-8 -*-
"""认领申请：提交、通过、驳回、撤回。权限与状态校验都在服务端。"""

from flask import Blueprint, abort, flash, g, redirect, request, url_for

from . import services, state
from .auth import login_required
from .db import get_db

bp = Blueprint("claims", __name__)


@bp.route("/items/<int:item_id>/claims", methods=("POST",))
@login_required
def create(item_id):
    conn = get_db()
    item = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if item is None or item["status"] == "removed":
        abort(404)
    if item["user_id"] == g.user["id"]:
        flash("不能对自己发布的信息提交申请", "error")
        return redirect(url_for("items.detail", item_id=item_id))
    message = request.form.get("message", "").strip()
    contact = request.form.get("contact", "").strip()
    if not 10 <= len(message) <= 300:
        flash("认领说明需 10–300 个字，写清特征便于发布者核对", "error")
        return redirect(url_for("items.detail", item_id=item_id))
    if not 3 <= len(contact) <= 50:
        flash("联系方式需 3–50 个字", "error")
        return redirect(url_for("items.detail", item_id=item_id))
    try:
        services.submit_claim(conn, item, g.user["id"], message, contact)
        flash("申请已提交，等待发布者审批", "success")
    except state.TransitionError:
        flash("该信息当前不接受申请（可能已被认领或关闭）", "error")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("items.detail", item_id=item_id))


@bp.route("/claims/<int:claim_id>/<action>", methods=("POST",))
@login_required
def handle(claim_id, action):
    if action not in ("approve", "reject", "cancel"):
        abort(404)
    conn = get_db()
    claim = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    if claim is None:
        abort(404)
    item = conn.execute("SELECT * FROM items WHERE id = ?", (claim["item_id"],)).fetchone()
    if item is None:
        abort(404)

    if action == "cancel":
        if claim["applicant_id"] != g.user["id"]:
            abort(403)
    elif item["user_id"] != g.user["id"] and g.user["role"] != "admin":
        abort(403)

    note = request.form.get("note", "").strip()
    try:
        if action == "approve":
            services.approve_claim(conn, claim, item, g.user["id"], note)
            flash("已通过申请，物品标记为已归还", "success")
        elif action == "reject":
            services.reject_claim(conn, claim, item, g.user["id"], note)
            flash("已驳回该申请", "success")
        else:
            services.cancel_claim(conn, claim, item, g.user["id"])
            flash("已撤回申请", "success")
    except state.TransitionError:
        flash("该申请已被处理，请刷新页面查看最新状态", "error")
    return redirect(url_for("items.detail", item_id=claim["item_id"]))
