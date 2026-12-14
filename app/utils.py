# -*- coding: utf-8 -*-
"""通用小工具：时间格式、图片落盘、分页计算。"""

import os
import uuid
from datetime import datetime

ALLOWED_IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "webp"}


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_str():
    return datetime.now().strftime("%Y-%m-%d")


def fmt_dt(value, with_time=True):
    """把数据库里的时间串裁成展示用格式；非法值原样返回。"""
    if not value:
        return ""
    text = str(value)
    if len(text) >= 16:
        return text[:16] if with_time else text[:10]
    return text


def save_image(file_storage, upload_dir):
    """保存上传图片，返回相对 static 的路径；无文件返回 None。"""
    if file_storage is None or not file_storage.filename:
        return None
    ext = os.path.splitext(file_storage.filename)[1].lower().lstrip(".")
    if ext not in ALLOWED_IMAGE_EXT:
        raise ValueError("图片格式仅支持 png / jpg / jpeg / gif / webp")
    if file_storage.mimetype and not file_storage.mimetype.startswith("image/"):
        raise ValueError("上传的文件不是图片")
    os.makedirs(upload_dir, exist_ok=True)
    name = "{}.{}".format(uuid.uuid4().hex, ext)
    file_storage.save(os.path.join(upload_dir, name))
    return "uploads/{}".format(name)


def clamp_page(raw, total_pages):
    """页码容错：非数字按 1，越界回落到合法区间。"""
    try:
        page = int(raw)
    except (TypeError, ValueError):
        page = 1
    if page < 1:
        page = 1
    if page > total_pages:
        page = total_pages
    return page


def page_count(total, per_page):
    if per_page < 1:
        return 1
    return max(1, (total + per_page - 1) // per_page)
