# -*- coding: utf-8 -*-
"""物品发布与检索：AC-2、AC-3、AC-4、AC-9。"""

from datetime import date, timedelta

from conftest import item_id_from, item_status, login, publish
from app.db import get_db


def test_publish_rejects_short_title(client, students):
    login(client, "2024001")
    resp = publish(client, title="短")
    assert resp.status_code == 400
    assert "标题需" in resp.get_data(as_text=True)


def test_publish_rejects_future_date(client, students):
    login(client, "2024001")
    future = (date.today() + timedelta(days=1)).isoformat()
    resp = publish(client, happened_at=future)
    assert resp.status_code == 400
    assert "不能晚于今天" in resp.get_data(as_text=True)


def test_publish_success(app, client, students):
    login(client, "2024001")
    resp = publish(client)
    assert resp.status_code == 302
    item_id = item_id_from(resp)
    assert item_status(app, item_id) == "open"

    page = client.get("/items/{}".format(item_id)).get_data(as_text=True)
    assert "测试物品标题" in page
    assert "进行中" in page

    listing = client.get("/items").get_data(as_text=True)
    assert "测试物品标题" in listing


def test_filter_combination(client, students):
    login(client, "2024001")
    publish(client, kind="found", category="电子设备", campus="东校区", title="组合检索命中条目")
    publish(client, kind="lost", category="钥匙", campus="西校区", title="组合检索排除条目")

    page = client.get("/items?kind=found&category=电子设备&campus=东校区").get_data(as_text=True)
    assert "组合检索命中条目" in page
    assert "组合检索排除条目" not in page


def test_keyword_search_matches_place_and_description(client, students):
    login(client, "2024001")
    publish(client, title="雨伞寻找", place="一食堂门口伞架", description="黑色长柄雨伞，伞柄有刻字，丢失于食堂门口。")
    page = client.get("/items?q=伞架").get_data(as_text=True)
    assert "雨伞寻找" in page

    page = client.get("/items?q=不存在的关键词xyz").get_data(as_text=True)
    assert "没有符合条件的记录" in page


def test_removed_item_hidden_from_guest(app, client, students):
    login(client, "2024001")
    item_id = item_id_from(publish(client, title="待下架物品"))
    with app.app_context():
        conn = get_db()
        with conn:
            conn.execute("UPDATE items SET status = 'removed', prev_status = 'open' WHERE id = ?", (item_id,))

    guest = app.test_client()
    assert guest.get("/items/{}".format(item_id)).status_code == 404
    listing = guest.get("/items").get_data(as_text=True)
    assert "待下架物品" not in listing


def test_edit_is_owner_only(app, client, students):
    login(client, "2024002")
    item_id = item_id_from(publish(client))

    other = app.test_client()
    login(other, "2024003")
    assert other.get("/items/{}/edit".format(item_id)).status_code == 403
    assert other.post("/items/{}/edit".format(item_id), data={"title": "篡改"}).status_code == 403

    owner_page = client.get("/items/{}/edit".format(item_id))
    assert owner_page.status_code == 200


def test_close_item_sets_closed(app, client, students):
    login(client, "2024001")
    item_id = item_id_from(publish(client))
    resp = client.post("/items/{}/close".format(item_id), follow_redirects=True)
    assert resp.status_code == 200
    assert item_status(app, item_id) == "closed"


def test_contact_visible_only_to_logged_in_users(app, client, students):
    login(client, "2024002")
    item_id = item_id_from(publish(client, contact="微信：secret_contact"))

    guest = app.test_client()
    guest_page = guest.get("/items/{}".format(item_id)).get_data(as_text=True)
    assert "secret_contact" not in guest_page
    assert "登录后可见" in guest_page

    viewer = app.test_client()
    login(viewer, "2024003")
    assert "secret_contact" in viewer.get("/items/{}".format(item_id)).get_data(as_text=True)


def test_pagination(client, students):
    login(client, "2024001")
    for index in range(10):
        publish(client, title="分页测试物品{:02d}".format(index))
    page = client.get("/items").get_data(as_text=True)
    assert "第 1 / 2 页" in page
