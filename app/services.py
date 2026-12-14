# -*- coding: utf-8 -*-
"""领域服务：跨表事务动作 + 审计日志。

约定：函数的第一个参数是 sqlite3 连接，不接收 request / g，便于单测。
任何改变状态的动作都必须在同一事务内写入 audit_logs。
"""

from . import state
from .utils import now_str


def log_action(db, actor_id, action, target_type, target_id, detail=""):
    db.execute(
        "INSERT INTO audit_logs (actor_id, action, target_type, target_id, detail, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (actor_id, action, target_type, target_id, detail, now_str()),
    )


# ---------------------------------------------------------------- 物品

def publish_item(db, user_id, data):
    ts = now_str()
    with db:
        cur = db.execute(
            "INSERT INTO items (user_id, kind, title, category, campus, place, happened_at,"
            " description, contact, image_path, status, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?)",
            (
                user_id,
                data["kind"],
                data["title"],
                data["category"],
                data["campus"],
                data["place"],
                data["happened_at"],
                data["description"],
                data["contact"],
                data.get("image_path"),
                ts,
                ts,
            ),
        )
        item_id = cur.lastrowid
        log_action(db, user_id, "item.publish", "item", item_id, "发布：{}".format(data["title"]))
    return item_id


def update_item(db, item, data):
    ts = now_str()
    with db:
        db.execute(
            "UPDATE items SET kind = ?, title = ?, category = ?, campus = ?, place = ?,"
            " happened_at = ?, description = ?, contact = ?, image_path = COALESCE(?, image_path),"
            " updated_at = ? WHERE id = ?",
            (
                data["kind"],
                data["title"],
                data["category"],
                data["campus"],
                data["place"],
                data["happened_at"],
                data["description"],
                data["contact"],
                data.get("image_path"),
                ts,
                item["id"],
            ),
        )
        log_action(db, item["user_id"], "item.update", "item", item["id"], "编辑信息")


def close_item(db, item, actor_id):
    new_status = state.next_item_status(item["status"], "close")
    ts = now_str()
    with db:
        db.execute("UPDATE items SET status = ?, updated_at = ? WHERE id = ?", (new_status, ts, item["id"]))
        log_action(db, actor_id, "item.close", "item", item["id"], "关闭结单")


# ---------------------------------------------------------------- 认领

def submit_claim(db, item, applicant_id, message, contact):
    state.next_item_status(item["status"], "submit_claim")
    exists = db.execute(
        "SELECT 1 FROM claims WHERE item_id = ? AND applicant_id = ? AND status = 'pending'",
        (item["id"], applicant_id),
    ).fetchone()
    if exists:
        raise ValueError("你已对这条信息提交过申请，请等待发布者处理")
    ts = now_str()
    with db:
        cur = db.execute(
            "INSERT INTO claims (item_id, applicant_id, message, contact, status, created_at)"
            " VALUES (?, ?, ?, ?, 'pending', ?)",
            (item["id"], applicant_id, message, contact, ts),
        )
        db.execute(
            "UPDATE items SET status = ?, updated_at = ? WHERE id = ?",
            (state.next_item_status(item["status"], "submit_claim"), ts, item["id"]),
        )
        log_action(db, applicant_id, "claim.submit", "claim", cur.lastrowid,
                   "物品 #{} 提交认领申请".format(item["id"]))
    return cur.lastrowid


def approve_claim(db, claim, item, handler_id, note=""):
    new_claim_status = state.next_claim_status(claim["status"], "approve")
    new_item_status = state.next_item_status(item["status"], "approve_claim")
    ts = now_str()
    with db:
        db.execute(
            "UPDATE claims SET status = ?, handled_at = ?, handler_id = ?, handle_note = ? WHERE id = ?",
            (new_claim_status, ts, handler_id, note or "审批通过", claim["id"]),
        )
        db.execute(
            "UPDATE claims SET status = 'rejected', handled_at = ?, handler_id = ?,"
            " handle_note = '物品已归还，系统自动关闭' WHERE item_id = ? AND id <> ? AND status = 'pending'",
            (ts, handler_id, item["id"], claim["id"]),
        )
        db.execute(
            "UPDATE items SET status = ?, updated_at = ? WHERE id = ?",
            (new_item_status, ts, item["id"]),
        )
        log_action(db, handler_id, "claim.approve", "claim", claim["id"],
                   "通过申请，物品 #{} 标记已归还".format(item["id"]))
    return new_item_status


def reject_claim(db, claim, item, handler_id, note=""):
    new_claim_status = state.next_claim_status(claim["status"], "reject")
    ts = now_str()
    with db:
        db.execute(
            "UPDATE claims SET status = ?, handled_at = ?, handler_id = ?, handle_note = ? WHERE id = ?",
            (new_claim_status, ts, handler_id, note or "不符合认领条件", claim["id"]),
        )
        _release_item_if_idle(db, item, ts)
        log_action(db, handler_id, "claim.reject", "claim", claim["id"],
                   "驳回申请：{}".format(note or "未填写意见"))
    return new_claim_status


def cancel_claim(db, claim, item, applicant_id):
    new_claim_status = state.next_claim_status(claim["status"], "cancel")
    ts = now_str()
    with db:
        db.execute(
            "UPDATE claims SET status = ?, handled_at = ?, handler_id = ?, handle_note = ? WHERE id = ?",
            (new_claim_status, ts, applicant_id, "申请人主动撤回", claim["id"]),
        )
        _release_item_if_idle(db, item, ts)
        log_action(db, applicant_id, "claim.cancel", "claim", claim["id"], "撤回认领申请")
    return new_claim_status


def _release_item_if_idle(db, item, ts):
    """没有待审申请时，物品从待交接回落到进行中。"""
    pending = db.execute(
        "SELECT COUNT(*) AS c FROM claims WHERE item_id = ? AND status = 'pending'", (item["id"],)
    ).fetchone()["c"]
    if pending or item["status"] != "reserved":
        return item["status"]
    new_status = state.next_item_status(item["status"], "release_claim")
    db.execute("UPDATE items SET status = ?, updated_at = ? WHERE id = ?", (new_status, ts, item["id"]))
    return new_status


# ---------------------------------------------------------------- 举报与下架

def report_item(db, item, reporter_id, reason, detail):
    exists = db.execute(
        "SELECT 1 FROM reports WHERE item_id = ? AND reporter_id = ? AND status = 'pending'",
        (item["id"], reporter_id),
    ).fetchone()
    if exists:
        raise ValueError("你已经举报过这条信息，等待管理员处理即可")
    with db:
        cur = db.execute(
            "INSERT INTO reports (item_id, reporter_id, reason, detail, status, created_at)"
            " VALUES (?, ?, ?, ?, 'pending', ?)",
            (item["id"], reporter_id, reason, detail, now_str()),
        )
        log_action(db, reporter_id, "report.submit", "report", cur.lastrowid,
                   "举报物品 #{}：{}".format(item["id"], reason))
    return cur.lastrowid


def handle_report(db, report, item, handler_id, action, note):
    """管理员处置举报：action = remove（下架物品）| dismiss（驳回举报）。"""
    if report["status"] != "pending":
        raise state.TransitionError("report 状态 {} 已处理".format(report["status"]))
    ts = now_str()
    with db:
        if action == "remove":
            new_item_status = state.next_item_status(item["status"], "remove")
            db.execute(
                "UPDATE items SET status = ?, prev_status = ?, updated_at = ? WHERE id = ?",
                (new_item_status, item["status"], ts, item["id"]),
            )
            db.execute(
                "UPDATE reports SET status = 'removed', handled_at = ?, handler_id = ?, handle_note = ?"
                " WHERE id = ?",
                (ts, handler_id, note, report["id"]),
            )
            db.execute(
                "UPDATE reports SET status = 'removed', handled_at = ?, handler_id = ?,"
                " handle_note = '物品已因其他举报下架' WHERE item_id = ? AND id <> ? AND status = 'pending'",
                (ts, handler_id, item["id"], report["id"]),
            )
            log_action(db, handler_id, "report.remove", "item", item["id"],
                       "举报成立并下架：{}".format(note))
        else:
            db.execute(
                "UPDATE reports SET status = 'dismissed', handled_at = ?, handler_id = ?, handle_note = ?"
                " WHERE id = ?",
                (ts, handler_id, note, report["id"]),
            )
            log_action(db, handler_id, "report.dismiss", "report", report["id"],
                       "举报驳回：{}".format(note))


def remove_item(db, item, actor_id, note=""):
    new_status = state.next_item_status(item["status"], "remove")
    ts = now_str()
    with db:
        db.execute(
            "UPDATE items SET status = ?, prev_status = ?, updated_at = ? WHERE id = ?",
            (new_status, item["status"], ts, item["id"]),
        )
        db.execute(
            "UPDATE reports SET status = 'removed', handled_at = ?, handler_id = ?,"
            " handle_note = '管理员直接下架' WHERE item_id = ? AND status = 'pending'",
            (ts, actor_id, item["id"]),
        )
        log_action(db, actor_id, "item.remove", "item", item["id"], note or "管理员下架")


def restore_item(db, item, actor_id):
    target = state.next_item_status(item["status"], "restore", item["prev_status"])
    ts = now_str()
    with db:
        db.execute(
            "UPDATE items SET status = ?, prev_status = NULL, updated_at = ? WHERE id = ?",
            (target, ts, item["id"]),
        )
        log_action(db, actor_id, "item.restore", "item", item["id"], "恢复为 {}".format(target))
    return target


# ---------------------------------------------------------------- 用户

def set_user_status(db, user, actor_id, action, note=""):
    if action not in ("ban", "unban"):
        raise ValueError("未知操作")
    new_status = "banned" if action == "ban" else "active"
    ts = now_str()
    with db:
        db.execute("UPDATE users SET status = ? WHERE id = ?", (new_status, user["id"]))
        if new_status == "banned":
            rows = db.execute(
                "SELECT id, status FROM items WHERE user_id = ? AND status IN ('open', 'reserved')",
                (user["id"],),
            ).fetchall()
            for row in rows:
                db.execute(
                    "UPDATE items SET status = 'removed', prev_status = ?, updated_at = ? WHERE id = ?",
                    (row["status"], ts, row["id"]),
                )
        log_action(db, actor_id, "user.{}".format(action), "user", user["id"],
                   note or ("封禁用户" if action == "ban" else "解封用户"))
