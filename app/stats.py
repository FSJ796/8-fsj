# -*- coding: utf-8 -*-
"""数据看板：核心指标、近 14 天趋势、分类与校区分布、状态构成。"""

from datetime import date, timedelta

from flask import Blueprint, render_template

from . import constants
from .db import get_db

bp = Blueprint("stats", __name__)


def build_summary(conn):
    """四个核心指标，首页与看板共用同一口径（FR-6.4）。"""
    row = conn.execute(
        "SELECT COUNT(*) AS total,"
        " COALESCE(SUM(CASE WHEN status <> 'removed' THEN 1 ELSE 0 END), 0) AS visible,"
        " COALESCE(SUM(CASE WHEN status = 'returned' THEN 1 ELSE 0 END), 0) AS returned,"
        " COALESCE(SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END), 0) AS open_count,"
        " COALESCE(SUM(CASE WHEN status = 'reserved' THEN 1 ELSE 0 END), 0) AS reserved_count,"
        " COALESCE(SUM(CASE WHEN status = 'removed' THEN 1 ELSE 0 END), 0) AS removed_count"
        " FROM items"
    ).fetchone()
    visible = row["visible"] or 0
    rate = round(row["returned"] * 100.0 / visible, 1) if visible else 0.0
    pending_reports = conn.execute(
        "SELECT COUNT(*) AS c FROM reports WHERE status = 'pending'"
    ).fetchone()["c"]
    return {
        "total": row["total"],
        "visible": visible,
        "returned": row["returned"],
        "open": row["open_count"],
        "reserved": row["reserved_count"],
        "removed": row["removed_count"],
        "rate": rate,
        "pending_reports": pending_reports,
    }


def _trend(conn, days=14):
    start = date.today() - timedelta(days=days - 1)
    rows = conn.execute(
        "SELECT substr(created_at, 1, 10) AS d, COUNT(*) AS c FROM items"
        " WHERE substr(created_at, 1, 10) >= ? GROUP BY d",
        (start.isoformat(),),
    ).fetchall()
    counts = {r["d"]: r["c"] for r in rows}
    series = []
    for i in range(days):
        day = start + timedelta(days=i)
        series.append({"label": day.strftime("%m-%d"), "count": counts.get(day.isoformat(), 0)})
    peak = max([p["count"] for p in series] + [1])
    for point in series:
        point["height"] = max(2, int(round(point["count"] * 100.0 / peak)))
    return series


def _group(conn, column):
    rows = conn.execute(
        "SELECT {} AS k, COUNT(*) AS c FROM items WHERE status <> 'removed'"
        " GROUP BY k ORDER BY c DESC".format(column)
    ).fetchall()
    total = sum(r["c"] for r in rows) or 1
    return [
        {"label": r["k"], "count": r["c"], "pct": max(2, int(round(r["c"] * 100.0 / total)))}
        for r in rows
    ]


def _status_mix(conn):
    rows = conn.execute("SELECT status, COUNT(*) AS c FROM items GROUP BY status").fetchall()
    counts = {r["status"]: r["c"] for r in rows}
    total = sum(counts.values())
    segments = []
    cursor = 0.0
    for key, label in constants.ITEM_STATUS.items():
        count = counts.get(key, 0)
        pct = count * 100.0 / total if total else 0.0
        segments.append(
            {
                "key": key,
                "label": label,
                "count": count,
                "pct": round(pct, 1),
                "color": constants.STATUS_COLOR[key],
                "from": round(cursor, 2),
                "to": round(cursor + pct, 2),
            }
        )
        cursor += pct
    gradient = ", ".join(
        "{} {}% {}%".format(s["color"], s["from"], s["to"]) for s in segments if s["pct"] > 0
    ) or "#eef2f6 0% 100%"
    return segments, gradient


@bp.route("/stats")
def index():
    conn = get_db()
    segments, gradient = _status_mix(conn)
    return render_template(
        "stats/index.html",
        summary=build_summary(conn),
        trend=_trend(conn),
        categories=_group(conn, "category"),
        campuses=_group(conn, "campus"),
        segments=segments,
        gradient=gradient,
    )
