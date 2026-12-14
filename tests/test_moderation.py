# -*- coding: utf-8 -*-
"""举报与后台处置：AC-10、AC-11、AC-13。"""

import os
import tempfile

from app import create_app
from app.db import get_db, init_db
from conftest import item_id_from, item_status, login, publish


def _report(client, item_id, reason="违规内容", detail="内容包含广告，请核实"):
    return client.post(
        "/items/{}/reports".format(item_id), data={"reason": reason, "detail": detail}
    )


def _pending_report_id(app):
    with app.app_context():
        row = get_db().execute("SELECT id FROM reports WHERE status = 'pending'").fetchone()
    return row["id"] if row else None


def _setup_item(app, students):
    owner = app.test_client()
    login(owner, "2024002")
    item_id = item_id_from(publish(owner, title="被举报的测试物品"))
    return owner, item_id


def test_report_submit_and_duplicate(app, students):
    _, item_id = _setup_item(app, students)
    reporter = app.test_client()
    login(reporter, "2024003")
    assert _report(reporter, item_id).status_code == 302
    assert _pending_report_id(app) is not None

    resp = _report(reporter, item_id, detail="再次举报同一内容")
    assert resp.status_code == 302
    page = reporter.get("/items/{}".format(item_id)).get_data(as_text=True)
    assert "举报过这条信息" in page


def test_owner_cannot_report_own_item(app, students):
    owner, item_id = _setup_item(app, students)
    _report(owner, item_id)
    assert _pending_report_id(app) is None


def test_admin_removes_item_via_report(app, students):
    _, item_id = _setup_item(app, students)
    reporter = app.test_client()
    login(reporter, "2024003")
    _report(reporter, item_id)
    report_id = _pending_report_id(app)

    admin = app.test_client()
    login(admin, "admin")
    resp = admin.post(
        "/admin/reports/{}/handle".format(report_id),
        data={"action": "remove", "note": "违规广告，予以下架"},
    )
    assert resp.status_code == 302
    assert item_status(app, item_id) == "removed"
    with app.app_context():
        report = get_db().execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    assert report["status"] == "removed"
    assert report["handle_note"] == "违规广告，予以下架"

    guest = app.test_client()
    assert guest.get("/items/{}".format(item_id)).status_code == 404


def test_handle_report_requires_note(app, students):
    _, item_id = _setup_item(app, students)
    reporter = app.test_client()
    login(reporter, "2024003")
    _report(reporter, item_id)
    report_id = _pending_report_id(app)

    admin = app.test_client()
    login(admin, "admin")
    admin.post("/admin/reports/{}/handle".format(report_id), data={"action": "remove", "note": ""})
    assert item_status(app, item_id) == "open"
    with app.app_context():
        report = get_db().execute("SELECT status FROM reports WHERE id = ?", (report_id,)).fetchone()
    assert report["status"] == "pending"


def test_dismiss_report_keeps_item(app, students):
    _, item_id = _setup_item(app, students)
    reporter = app.test_client()
    login(reporter, "2024003")
    _report(reporter, item_id)
    report_id = _pending_report_id(app)

    admin = app.test_client()
    login(admin, "admin")
    admin.post(
        "/admin/reports/{}/handle".format(report_id),
        data={"action": "dismiss", "note": "已核实为正常招领信息"},
    )
    assert item_status(app, item_id) == "open"
    with app.app_context():
        report = get_db().execute("SELECT status FROM reports WHERE id = ?", (report_id,)).fetchone()
    assert report["status"] == "dismissed"


def test_remove_and_restore_keeps_previous_status(app, students):
    owner, item_id = _setup_item(app, students)
    applicant = app.test_client()
    login(applicant, "2024003")
    applicant.post(
        "/items/{}/claims".format(item_id),
        data={"message": "这是我丢失的物品，特征描述如下：黑色耳机。", "contact": "微信：wang"},
    )
    assert item_status(app, item_id) == "reserved"

    admin = app.test_client()
    login(admin, "admin")
    admin.post("/admin/items/{}/remove".format(item_id), data={"note": "临时下架核查"})
    assert item_status(app, item_id) == "removed"
    with app.app_context():
        prev = get_db().execute("SELECT prev_status FROM items WHERE id = ?", (item_id,)).fetchone()["prev_status"]
    assert prev == "reserved"

    admin.post("/admin/items/{}/restore".format(item_id))
    assert item_status(app, item_id) == "reserved"


def test_ban_user_down_lists_items(app, students):
    owner, item_id = _setup_item(app, students)
    admin = app.test_client()
    login(admin, "admin")
    resp = admin.post(
        "/admin/users/{}/toggle".format(students["2024002"]), data={"action": "ban"}
    )
    assert resp.status_code == 302
    with app.app_context():
        user = get_db().execute("SELECT status FROM users WHERE id = ?", (students["2024002"],)).fetchone()
    assert user["status"] == "banned"
    assert item_status(app, item_id) == "removed"
    assert guest_detail_missing(app, item_id)


def guest_detail_missing(app, item_id):
    return app.test_client().get("/items/{}".format(item_id)).status_code == 404


def test_admin_cannot_ban_self(app, students):
    admin = app.test_client()
    login(admin, "admin")
    resp = admin.post(
        "/admin/users/{}/toggle".format(students["admin"]), data={"action": "ban"}, follow_redirects=True
    )
    assert resp.status_code == 200
    assert "不能对自己执行封禁" in resp.get_data(as_text=True)


def test_review_page_requires_admin(app, students):
    student = app.test_client()
    login(student, "2024001")
    assert student.get("/admin/review").status_code == 403


def test_csrf_protection_rejects_missing_token():
    workdir = tempfile.mkdtemp(prefix="lostfound-csrf-")
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "DATABASE": os.path.join(workdir, "csrf.sqlite3"),
            "UPLOAD_DIR": os.path.join(workdir, "uploads"),
            "CSRF_ENABLED": True,
        }
    )
    with app.app_context():
        init_db()
    resp = app.test_client().post("/login", data={"student_no": "2024001", "password": "123456"})
    assert resp.status_code == 400
    assert "CSRF" in resp.get_data(as_text=True)
