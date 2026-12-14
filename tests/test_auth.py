# -*- coding: utf-8 -*-
"""账号相关：AC-1、AC-11。"""

from conftest import login
from app.db import get_db


def test_register_then_login(client, app):
    resp = client.post(
        "/register",
        data={"student_no": "2024100", "name": "新同学", "password": "abc123", "password2": "abc123"},
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")

    resp = client.post("/login", data={"student_no": "2024100", "password": "abc123"}, follow_redirects=True)
    assert resp.status_code == 200
    assert "欢迎回来" in resp.get_data(as_text=True)
    assert "新同学" in resp.get_data(as_text=True)


def test_register_rejects_duplicate(client, students):
    data = {"student_no": "2024001", "name": "重名", "password": "123456", "password2": "123456"}
    resp = client.post("/register", data=data, follow_redirects=True)
    assert resp.status_code == 400
    assert "该学号已注册" in resp.get_data(as_text=True)


def test_register_rejects_password_mismatch(client):
    data = {"student_no": "2024101", "name": "新同学", "password": "abc123", "password2": "abc124"}
    resp = client.post("/register", data=data, follow_redirects=True)
    assert resp.status_code == 400
    assert "两次输入的密码不一致" in resp.get_data(as_text=True)


def test_login_with_wrong_password(client, students):
    resp = client.post("/login", data={"student_no": "2024001", "password": "wrong"})
    assert resp.status_code == 400
    assert "学号或密码不正确" in resp.get_data(as_text=True)


def test_banned_user_cannot_login(client, students, app):
    with app.app_context():
        conn = get_db()
        with conn:
            conn.execute("UPDATE users SET status = 'banned' WHERE student_no = '2024003'")
    resp = client.post("/login", data={"student_no": "2024003", "password": "123456"})
    assert resp.status_code == 403
    assert "封禁" in resp.get_data(as_text=True)


def test_restricted_page_redirects_to_login(client):
    resp = client.get("/me/items")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_logout_clears_session(client, students):
    login(client, "2024001")
    client.post("/logout")
    resp = client.get("/me/items")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]
