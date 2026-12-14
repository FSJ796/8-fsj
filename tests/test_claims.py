# -*- coding: utf-8 -*-
"""认领链路：AC-5、AC-6、AC-7、AC-8、AC-14。"""

from conftest import claim_row, item_id_from, item_status, login, only_claim_id, publish
from app.db import get_db


def _apply(client, item_id, message="充电盒有贴纸痕迹，编号 8821，请核对。"):
    return client.post(
        "/items/{}/claims".format(item_id),
        data={"message": message, "contact": "微信：wang_2024"},
    )


def test_full_claim_flow(app, students):
    owner = app.test_client()
    login(owner, "2024002")
    item_id = item_id_from(publish(owner))

    applicant = app.test_client()
    login(applicant, "2024003")
    assert _apply(applicant, item_id).status_code == 302
    assert item_status(app, item_id) == "reserved"

    claim_id = only_claim_id(app, item_id)
    assert claim_row(app, claim_id)["status"] == "pending"

    assert owner.post("/claims/{}/approve".format(claim_id), data={"note": "描述一致"}).status_code == 302
    assert item_status(app, item_id) == "returned"
    assert claim_row(app, claim_id)["status"] == "approved"

    with app.app_context():
        logs = get_db().execute(
            "SELECT COUNT(*) AS c FROM audit_logs WHERE action = 'claim.approve'"
        ).fetchone()["c"]
    assert logs == 1


def test_duplicate_pending_claim_rejected(app, students):
    owner = app.test_client()
    login(owner, "2024002")
    item_id = item_id_from(publish(owner))

    applicant = app.test_client()
    login(applicant, "2024003")
    _apply(applicant, item_id)
    resp = _apply(applicant, item_id, message="我再申请一次，描述同样是充电盒贴纸。")
    assert resp.status_code == 302
    page = applicant.get("/items/{}".format(item_id)).get_data(as_text=True)
    assert "提交过申请" in page


def test_cannot_claim_own_item(app, students):
    owner = app.test_client()
    login(owner, "2024002")
    item_id = item_id_from(publish(owner))
    _apply(owner, item_id)
    assert item_status(app, item_id) == "open"


def test_reject_releases_item(app, students):
    owner = app.test_client()
    login(owner, "2024002")
    item_id = item_id_from(publish(owner))

    applicant = app.test_client()
    login(applicant, "2024003")
    _apply(applicant, item_id)
    claim_id = only_claim_id(app, item_id)

    owner.post("/claims/{}/reject".format(claim_id), data={"note": "特征不符"})
    assert claim_row(app, claim_id)["status"] == "rejected"
    assert item_status(app, item_id) == "open"


def test_cancel_claim_releases_item(app, students):
    owner = app.test_client()
    login(owner, "2024002")
    item_id = item_id_from(publish(owner))

    applicant = app.test_client()
    login(applicant, "2024003")
    _apply(applicant, item_id)
    claim_id = only_claim_id(app, item_id)

    applicant.post("/claims/{}/cancel".format(claim_id))
    assert claim_row(app, claim_id)["status"] == "cancelled"
    assert item_status(app, item_id) == "open"


def test_third_user_cannot_approve(app, students):
    owner = app.test_client()
    login(owner, "2024002")
    item_id = item_id_from(publish(owner))

    applicant = app.test_client()
    login(applicant, "2024003")
    _apply(applicant, item_id)
    claim_id = only_claim_id(app, item_id)

    stranger = app.test_client()
    login(stranger, "2024001")
    assert stranger.post("/claims/{}/approve".format(claim_id)).status_code == 403
    assert item_status(app, item_id) == "reserved"


def test_approve_auto_rejects_other_pending_claims(app, students):
    owner = app.test_client()
    login(owner, "2024002")
    item_id = item_id_from(publish(owner))

    first = app.test_client()
    login(first, "2024003")
    _apply(first, item_id)
    second = app.test_client()
    login(second, "2024001")
    _apply(second, item_id, message="我也认为这是我的耳机，编号后四位 8821。")

    with app.app_context():
        rows = get_db().execute("SELECT id FROM claims WHERE item_id = ? ORDER BY id", (item_id,)).fetchall()
    first_id, second_id = rows[0]["id"], rows[1]["id"]

    owner.post("/claims/{}/approve".format(first_id))
    assert claim_row(app, first_id)["status"] == "approved"
    assert claim_row(app, second_id)["status"] == "rejected"
    assert item_status(app, item_id) == "returned"


def test_claim_requires_minimum_message(app, students):
    owner = app.test_client()
    login(owner, "2024002")
    item_id = item_id_from(publish(owner))

    applicant = app.test_client()
    login(applicant, "2024003")
    _apply(applicant, item_id, message="是我的")
    assert item_status(app, item_id) == "open"
