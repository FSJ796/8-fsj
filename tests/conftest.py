# -*- coding: utf-8 -*-
"""pytest 公共夹具与辅助函数：临时数据库 + 便捷登录/发布。"""

import os
import tempfile
from datetime import date

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db, init_db


@pytest.fixture
def app():
    workdir = tempfile.mkdtemp(prefix="lostfound-test-")
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "DATABASE": os.path.join(workdir, "test.sqlite3"),
            "UPLOAD_DIR": os.path.join(workdir, "uploads"),
            "CSRF_ENABLED": False,
        }
    )
    with application.app_context():
        init_db()
    return application


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def students(app):
    """预置三个学生与一个管理员，返回 {账号: 用户 id}。"""
    accounts = {
        "2024001": ("方圣军", "student"),
        "2024002": ("李同学", "student"),
        "2024003": ("王同学", "student"),
        "admin": ("平台管理员", "admin"),
    }
    with app.app_context():
        conn = get_db()
        ids = {}
        with conn:
            for student_no, (name, role) in accounts.items():
                cur = conn.execute(
                    "INSERT INTO users (student_no, name, password_hash, role, status, created_at)"
                    " VALUES (?, ?, ?, ?, 'active', '2026-12-01 10:00:00')",
                    (student_no, name, generate_password_hash("123456"), role),
                )
                ids[student_no] = cur.lastrowid
        return ids


def login(client, student_no, password="123456"):
    return client.post("/login", data={"student_no": student_no, "password": password})


def item_form(**overrides):
    data = {
        "kind": "found",
        "title": "测试物品标题",
        "category": "电子设备",
        "campus": "东校区",
        "place": "图书馆 3F",
        "happened_at": date.today().isoformat(),
        "description": "这是一段超过十个字的物品描述，用于自动化测试。",
        "contact": "微信：test_user",
    }
    data.update(overrides)
    return data


def publish(client, **overrides):
    return client.post("/items/new", data=item_form(**overrides))


def item_id_from(response):
    """/items/12 → 12"""
    return int(response.headers["Location"].rstrip("/").split("/")[-1])


def item_row(app, item_id):
    with app.app_context():
        return get_db().execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()


def item_status(app, item_id):
    return item_row(app, item_id)["status"]


def claim_row(app, claim_id):
    with app.app_context():
        return get_db().execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()


def only_claim_id(app, item_id):
    with app.app_context():
        rows = get_db().execute("SELECT id FROM claims WHERE item_id = ?", (item_id,)).fetchall()
    assert len(rows) == 1
    return rows[0]["id"]
