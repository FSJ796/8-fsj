# -*- coding: utf-8 -*-
"""物品：首页、检索列表、详情、发布、编辑、关闭、举报。"""

from datetime import datetime

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from . import constants, services, state, stats
from .auth import login_required
from .db import get_db
from .utils import clamp_page, page_count, save_image, today_str

bp = Blueprint("items", __name__)


def _is_admin():
    return g.user is not None and g.user["role"] == "admin"


def get_item_or_404(item_id):
    """取物品；已下架对非管理员视作不存在（FR-3.4）。"""
    item = get_db().execute(
        "SELECT i.*, u.name AS owner_name FROM items i JOIN users u ON u.id = i.user_id WHERE i.id = ?",
        (item_id,),
    ).fetchone()
    if item is None or (item["status"] == "removed" and not _is_admin()):
        abort(404)
    return item


def build_where(filters, viewer_is_admin):
    """把筛选条件翻译成 SQL 片段，值全部走占位符。"""
    clauses = []
    params = []
    if not viewer_is_admin:
        clauses.append("i.status <> 'removed'")
    if filters["q"]:
        like = "%{}%".format(filters["q"])
        clauses.append("(i.title LIKE ? OR i.description LIKE ? OR i.place LIKE ?)")
        params.extend([like, like, like])
    if filters["kind"] in constants.KINDS:
        clauses.append("i.kind = ?")
        params.append(filters["kind"])
    if filters["category"] in constants.CATEGORIES:
        clauses.append("i.category = ?")
        params.append(filters["category"])
    if filters["campus"] in constants.CAMPUSES:
        clauses.append("i.campus = ?")
        params.append(filters["campus"])
    if filters["status"] in constants.ITEM_STATUS:
        clauses.append("i.status = ?")
        params.append(filters["status"])
    if filters["date_from"]:
        clauses.append("i.happened_at >= ?")
        params.append(filters["date_from"])
    if filters["date_to"]:
        clauses.append("i.happened_at <= ?")
        params.append(filters["date_to"])
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


def read_filters():
    args = request.args
    return {
        "q": args.get("q", "").strip(),
        "kind": args.get("kind", ""),
        "category": args.get("category", ""),
        "campus": args.get("campus", ""),
        "status": args.get("status", ""),
        "date_from": args.get("date_from", ""),
        "date_to": args.get("date_to", ""),
        "sort": args.get("sort", "newest"),
    }


@bp.route("/")
def index():
    conn = get_db()
    latest = conn.execute(
        "SELECT i.*, u.name AS owner_name FROM items i JOIN users u ON u.id = i.user_id"
        " WHERE i.status <> 'removed' ORDER BY i.created_at DESC, i.id DESC LIMIT 6"
    ).fetchall()
    return render_template("index.html", items=latest, summary=stats.build_summary(conn))


@bp.route("/items")
def list_items():
    conn = get_db()
    filters = read_filters()
    where, params = build_where(filters, _is_admin())
    total = conn.execute("SELECT COUNT(*) AS c FROM items i" + where, params).fetchone()["c"]
    per_page = current_app.config["ITEMS_PER_PAGE"]
    total_pages = page_count(total, per_page)
    page = clamp_page(request.args.get("page"), total_pages)
    order = "i.created_at ASC, i.id ASC" if filters["sort"] == "oldest" else "i.created_at DESC, i.id DESC"
    rows = conn.execute(
        "SELECT i.*, u.name AS owner_name FROM items i JOIN users u ON u.id = i.user_id"
        + where
        + " ORDER BY "
        + order
        + " LIMIT ? OFFSET ?",
        params + [per_page, (page - 1) * per_page],
    ).fetchall()
    base_args = {k: v for k, v in filters.items() if v}
    return render_template(
        "items/list.html",
        items=rows,
        filters=filters,
        total=total,
        page=page,
        total_pages=total_pages,
        base_args=base_args,
    )


@bp.route("/items/<int:item_id>")
def detail(item_id):
    item = get_item_or_404(item_id)
    conn = get_db()
    is_owner = g.user is not None and g.user["id"] == item["user_id"]
    claims = []
    my_claim = None
    can_apply = False
    if g.user is not None:
        if is_owner or _is_admin():
            claims = conn.execute(
                "SELECT c.*, u.name AS applicant_name FROM claims c JOIN users u ON u.id = c.applicant_id"
                " WHERE c.item_id = ? ORDER BY c.created_at DESC",
                (item_id,),
            ).fetchall()
        else:
            my_claim = conn.execute(
                "SELECT * FROM claims WHERE item_id = ? AND applicant_id = ? ORDER BY id DESC LIMIT 1",
                (item_id, g.user["id"]),
            ).fetchone()
            can_apply = item["status"] in ("open", "reserved") and (
                my_claim is None or my_claim["status"] in ("rejected", "cancelled")
            )
    return render_template(
        "items/detail.html",
        item=item,
        claims=claims,
        my_claim=my_claim,
        can_apply=can_apply,
        is_owner=is_owner,
        is_admin=_is_admin(),
    )


def _validate_item_form(form):
    data = {
        "kind": form.get("kind", ""),
        "title": form.get("title", "").strip(),
        "category": form.get("category", ""),
        "campus": form.get("campus", ""),
        "place": form.get("place", "").strip(),
        "happened_at": form.get("happened_at", "").strip(),
        "description": form.get("description", "").strip(),
        "contact": form.get("contact", "").strip(),
    }
    if data["kind"] not in constants.KINDS:
        return data, "请选择信息类型（寻物 / 招领）"
    if not 4 <= len(data["title"]) <= 50:
        return data, "标题需 4–50 个字"
    if data["category"] not in constants.CATEGORIES:
        return data, "请选择正确的分类"
    if data["campus"] not in constants.CAMPUSES:
        return data, "请选择正确的校区"
    if not 2 <= len(data["place"]) <= 40:
        return data, "地点需 2–40 个字"
    try:
        happened = datetime.strptime(data["happened_at"], "%Y-%m-%d").date()
    except ValueError:
        return data, "发生日期格式不正确"
    if happened > datetime.strptime(today_str(), "%Y-%m-%d").date():
        return data, "发生日期不能晚于今天"
    if not 10 <= len(data["description"]) <= 500:
        return data, "描述需 10–500 个字，写清特征更容易找回"
    if not 3 <= len(data["contact"]) <= 50:
        return data, "联系方式需 3–50 个字"
    return data, None


def _read_image(form_files):
    try:
        return save_image(form_files.get("image"), current_app.config["UPLOAD_DIR"]), None
    except ValueError as exc:
        return None, str(exc)


@bp.route("/items/new", methods=("GET", "POST"))
@login_required
def create():
    form = request.form
    if request.method == "POST":
        data, error = _validate_item_form(form)
        if error is None:
            data["image_path"], error = _read_image(request.files)
        if error is None:
            item_id = services.publish_item(get_db(), g.user["id"], data)
            flash("发布成功，可继续补充图片或等待认领申请", "success")
            return redirect(url_for("items.detail", item_id=item_id))
        flash(error, "error")
        return render_template("items/form.html", form=form, mode="create"), 400
    return render_template(
        "items/form.html",
        form={"kind": request.args.get("kind", "found")},
        mode="create",
    )


@bp.route("/items/<int:item_id>/edit", methods=("GET", "POST"))
@login_required
def edit(item_id):
    item = get_item_or_404(item_id)
    if item["user_id"] != g.user["id"]:
        abort(403)
    if request.method == "POST":
        if item["status"] != "open":
            flash("只有进行中的信息可以编辑", "error")
            return redirect(url_for("items.detail", item_id=item_id))
        data, error = _validate_item_form(request.form)
        if error is None:
            data["image_path"], error = _read_image(request.files)
        if error is None:
            services.update_item(get_db(), item, data)
            flash("修改已保存", "success")
            return redirect(url_for("items.detail", item_id=item_id))
        flash(error, "error")
        return render_template("items/form.html", form=request.form, mode="edit", item=item), 400
    return render_template("items/form.html", form=dict(item), mode="edit", item=item)


@bp.route("/items/<int:item_id>/close", methods=("POST",))
@login_required
def close(item_id):
    item = get_item_or_404(item_id)
    if item["user_id"] != g.user["id"] and not _is_admin():
        abort(403)
    try:
        services.close_item(get_db(), item, g.user["id"])
        flash("已关闭结单", "success")
    except state.TransitionError:
        flash("当前状态不允许关闭（可能已被他人处理）", "error")
    return redirect(url_for("items.detail", item_id=item_id))


@bp.route("/items/<int:item_id>/reports", methods=("POST",))
@login_required
def report(item_id):
    item = get_item_or_404(item_id)
    if item["user_id"] == g.user["id"]:
        flash("不能举报自己发布的信息", "error")
        return redirect(url_for("items.detail", item_id=item_id))
    reason = request.form.get("reason", "")
    detail = request.form.get("detail", "").strip()
    if reason not in constants.REPORT_REASONS:
        flash("请选择举报理由", "error")
        return redirect(url_for("items.detail", item_id=item_id))
    try:
        services.report_item(get_db(), item, g.user["id"], reason, detail)
        flash("举报已提交，管理员会尽快处理", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("items.detail", item_id=item_id))
