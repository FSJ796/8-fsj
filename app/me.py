# -*- coding: utf-8 -*-
"""个人中心：我的发布、我的申请。"""

from flask import Blueprint, g, render_template, request

from . import constants
from .auth import login_required
from .db import get_db

bp = Blueprint("me", __name__, url_prefix="/me")


@bp.route("/items")
@login_required
def items():
    status = request.args.get("status", "")
    sql = (
        "SELECT i.*,"
        " (SELECT COUNT(*) FROM claims c WHERE c.item_id = i.id AND c.status = 'pending') AS pending_claims"
        " FROM items i WHERE i.user_id = ?"
    )
    params = [g.user["id"]]
    if status in constants.ITEM_STATUS:
        sql += " AND i.status = ?"
        params.append(status)
    sql += " ORDER BY i.created_at DESC, i.id DESC"
    rows = get_db().execute(sql, params).fetchall()
    return render_template("me/items.html", items=rows, status=status)


@bp.route("/claims")
@login_required
def claims():
    status = request.args.get("status", "")
    sql = (
        "SELECT c.*, i.title AS item_title, i.status AS item_status,"
        " (SELECT u.name FROM users u WHERE u.id = c.handler_id) AS handler_name"
        " FROM claims c JOIN items i ON i.id = c.item_id WHERE c.applicant_id = ?"
    )
    params = [g.user["id"]]
    if status in constants.CLAIM_STATUS:
        sql += " AND c.status = ?"
        params.append(status)
    sql += " ORDER BY c.created_at DESC, c.id DESC"
    rows = get_db().execute(sql, params).fetchall()
    return render_template("me/claims.html", claims=rows, status=status)
