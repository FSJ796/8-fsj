# -*- coding: utf-8 -*-
"""数据看板：AC-12。"""

from datetime import datetime

from app.db import get_db
from conftest import login


def _seed(app, owner_id, statuses):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with app.app_context():
        conn = get_db()
        with conn:
            for index, status in enumerate(statuses):
                conn.execute(
                    "INSERT INTO items (user_id, kind, title, category, campus, place, happened_at,"
                    " description, contact, status, created_at, updated_at)"
                    " VALUES (?, 'found', ?, '电子设备', '东校区', '测试地点', '2026-12-10',"
                    " '这是一段用于看板测试的描述内容。', '微信：test', ?, ?, ?)",
                    (owner_id, "看板测试物品{:02d}".format(index), status, now, now),
                )


def test_recovery_rate_matches_definition(app, client, students):
    _seed(app, students["2024001"], ["returned"] * 3 + ["removed"] + ["open"] * 6)
    page = client.get("/stats").get_data(as_text=True)
    assert "找回率" in page
    assert "33.3" in page


def test_stats_page_renders_for_guest(client):
    resp = client.get("/stats")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "近 14 天发布趋势" in html
    assert "分类分布" in html


def test_home_summary_uses_same_numbers(app, client, students):
    _seed(app, students["2024001"], ["returned"] * 2 + ["open"])
    page = client.get("/").get_data(as_text=True)
    assert "66.7" in page
