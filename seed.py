# -*- coding: utf-8 -*-
"""演示数据脚本：python seed.py

会删除并重建 instance/lostfound.sqlite3，仅用于本地演示与验收。
"""

import os
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db, init_db


def moment(days_ago, hour=10, minute=0):
    base = datetime.now() - timedelta(days=days_ago)
    return base.replace(hour=hour, minute=minute, second=0, microsecond=0)


def stamp(days_ago, hour=10, minute=0):
    return moment(days_ago, hour, minute).strftime("%Y-%m-%d %H:%M:%S")


def day_text(days_ago):
    return moment(days_ago).strftime("%Y-%m-%d")


USERS = [
    ("admin", "平台管理员", "admin123", "admin"),
    ("2024001", "方圣军", "123456", "student"),
    ("2024002", "李同学", "123456", "student"),
    ("2024003", "王同学", "123456", "student"),
]

# owner, kind, title, category, campus, place, 发生日(几天前), 描述, 联系方式, 状态, 发布日(几天前)
ITEMS = [
    ("2024002", "found", "黑色无线耳机（带充电盒）", "电子设备", "东校区", "图书馆 3F 自习区 A12 座", 2,
     "在图书馆三楼自习区捡到一副黑色无线耳机，充电盒背面有贴纸痕迹。已交给图书馆前台代管，可凭充电盒内编号认领。",
     "微信：li_lib_2024", "reserved", 2),
    ("2024003", "lost", "求找回：校园卡（姓名王同学）", "证件卡片", "南校区", "二食堂二楼窗口", 3,
     "12 月 10 日中午在二食堂二楼刷卡后忘记取走，卡面贴有蓝色卡通贴纸，姓名王同学，捡到请联系我，谢谢。",
     "手机：138****2201", "open", 3),
    ("2024002", "found", "一串宿舍钥匙（挂小熊挂坠）", "钥匙", "西校区", "体育馆门口", 5,
     "体育馆门口地上捡到一串钥匙，共三把，挂着小熊挂坠。已交到西校区保卫处值班室，可凭描述认领。",
     "微信：li_sport_2024", "returned", 5),
    ("2024003", "found", "棕色短款钱包", "钱包箱包", "东校区", "教学楼 A 座 305", 6,
     "教室最后一排捡到棕色短款钱包，内有校园卡与少量现金，未翻动，已交辅导员。请失主联系辅导员核对。",
     "手机：138****2201", "returned", 6),
    ("2024001", "lost", "寻找蓝牙耳机，白色，刻有字母 L", "电子设备", "东校区", "教学楼 B204", 4,
     "白色蓝牙耳机一只，充电盒底部刻有字母 L，最后一次使用是在 B204 上晚课，可能在座位抽屉里。",
     "微信：fang_lf", "open", 4),
    ("2024001", "found", "高等数学教材（内有笔记）", "书籍资料", "北校区", "图书馆 2F 还书处", 7,
     "还书处捡到一本《高等数学》上册，扉页写有名字和班级，内有大量手写笔记，已在书内夹纸条留言。",
     "微信：fang_lf", "open", 7),
    ("2024002", "found", "羽毛球拍（YONEX，紫色手胶）", "运动器材", "东校区", "操场东侧球场", 8,
     "球场边捡到一支羽毛球拍，紫色手胶，拍框有轻微磕碰。已放在体育器材室，请凭拍杆编号认领。",
     "微信：li_sport_2024", "returned", 8),
    ("2024003", "lost", "黑色雨伞，伞柄有刻字", "衣物配饰", "西校区", "一食堂门口伞架", 9,
     "黑色长柄雨伞，伞柄刻有两个字母，12 月 5 日中午放在一食堂门口伞架后不见，如有捡到请联系。",
     "手机：138****2201", "open", 9),
    ("2024001", "found", "学生证（张同学）", "证件卡片", "南校区", "快递驿站取件台", 10,
     "快递驿站取件台上捡到学生证一张，姓名张同学。已交驿站工作人员保管，请本人携身份证前往领取。",
     "微信：fang_lf", "closed", 10),
    ("2024003", "found", "代刷校园卡，价格私聊", "其他", "西校区", "线上", 6,
     "代刷校园卡服务，价格私聊，长期有效，量大从优。", "微信：abc_xxx", "removed", 6),
    ("2024002", "found", "银色运动手环，屏幕有裂痕", "电子设备", "东校区", "操场看台", 1,
     "看台第三排捡到银色运动手环，表带为黑色硅胶，屏幕右上角有裂痕，充电后可正常开机。",
     "微信：li_sport_2024", "open", 1),
    ("2024001", "lost", "宿舍钥匙丢失，共两把", "钥匙", "北校区", "5 号宿舍楼", 0,
     "昨晚回宿舍发现钥匙不见了，共两把，一把带门禁牌，可能在 5 号楼楼道或洗衣房附近，捡到请留言。",
     "微信：fang_lf", "open", 0),
    ("2024003", "found", "保温杯（深灰色，杯身有贴纸）", "其他", "东校区", "教学楼 C 区走廊", 11,
     "走廊窗台捡到深灰色保温杯，杯身贴着两张动漫贴纸，已放教学楼值班室。", "手机：138****2201", "returned", 11),
    ("2024002", "lost", "寻找《数据结构》课本", "书籍资料", "西校区", "图书馆 4F 自习区", 12,
     "《数据结构（C 语言版）》一本，书内夹着复习提纲手稿，12 月 2 日在 4F 自习区丢失，对我很重要。",
     "微信：li_lib_2024", "open", 12),
]

# item 序号, 申请人, 说明, 状态, 处理意见
CLAIMS = [
    (0, "2024003", "充电盒背面有圆形贴纸痕，左耳有细微划痕，编号应为 8821。", "pending", None),
    (2, "2024001", "钥匙串上有小熊挂坠，三把钥匙其中一把是门禁卡。", "approved", "描述一致，已在保卫处完成交接"),
    (3, "2024003", "钱包内有我本人的校园卡，现金约 60 元。", "approved", "已当面向辅导员核对归还"),
    (6, "2024001", "球拍杆号 YY-2041，紫色手胶是我缠的。", "approved", "编号一致，已归还"),
    (12, "2024002", "杯子贴纸是《排球少年》和《海贼王》各一张。", "approved", "贴纸描述一致，已取回"),
    (10, "2024003", "手环是我上周丢的，屏幕裂痕在右上角。", "pending", None),
]

# item 序号, 举报人, 理由, 补充, 状态, 处置意见
REPORTS = [
    (9, "2024001", "违规内容", "平台被当作广告渠道，代刷校园卡属于违规行为。", "pending", None),
    (0, "2024003", "虚假信息", "怀疑有人冒领，请管理员核实物品编号。", "pending", None),
    (8, "2024002", "物品已归还", "学生证已由本人取走，信息可以关了。", "dismissed", "已核实信息已关闭，无需下架"),
]


def main():
    app = create_app()
    path = app.config["DATABASE"]
    if os.path.exists(path):
        os.remove(path)
    with app.app_context():
        init_db()
        conn = get_db()
        user_ids = {}
        with conn:
            for student_no, name, password, role in USERS:
                cur = conn.execute(
                    "INSERT INTO users (student_no, name, password_hash, role, status, created_at)"
                    " VALUES (?, ?, ?, ?, 'active', ?)",
                    (student_no, name, generate_password_hash(password), role, stamp(20)),
                )
                user_ids[student_no] = cur.lastrowid

            item_ids = []
            for owner, kind, title, category, campus, place, happened_ago, description, contact, status, created_ago in ITEMS:
                cur = conn.execute(
                    "INSERT INTO items (user_id, kind, title, category, campus, place, happened_at,"
                    " description, contact, image_path, status, prev_status, created_at, updated_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?)",
                    (
                        user_ids[owner], kind, title, category, campus, place, day_text(happened_ago),
                        description, contact, status,
                        "open" if status == "removed" else None,
                        stamp(created_ago, hour=9 + created_ago % 8),
                        stamp(max(0, created_ago - 1), hour=16),
                    ),
                )
                item_ids.append(cur.lastrowid)

            for item_index, applicant, message, status, note in CLAIMS:
                created = stamp(max(0, ITEMS[item_index][10] - 0), hour=19)
                handled = stamp(max(0, ITEMS[item_index][10] - 1), hour=11) if status != "pending" else None
                conn.execute(
                    "INSERT INTO claims (item_id, applicant_id, message, contact, status, created_at,"
                    " handled_at, handler_id, handle_note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        item_ids[item_index], user_ids[applicant], message,
                        "微信：user_{}".format(applicant[-4:]), status, created, handled,
                        user_ids[ITEMS[item_index][0]] if status != "pending" else None,
                        note,
                    ),
                )

            for item_index, reporter, reason, detail, status, note in REPORTS:
                handled = stamp(1, hour=15) if status != "pending" else None
                conn.execute(
                    "INSERT INTO reports (item_id, reporter_id, reason, detail, status, created_at,"
                    " handled_at, handler_id, handle_note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        item_ids[item_index], user_ids[reporter], reason, detail, status,
                        stamp(max(0, ITEMS[item_index][10] - 0), hour=20), handled,
                        user_ids["admin"] if status != "pending" else None, note,
                    ),
                )

            conn.execute(
                "INSERT INTO audit_logs (actor_id, action, target_type, target_id, detail, created_at)"
                " VALUES (?, 'item.remove', 'item', ?, '举报成立并下架：违规广告内容', ?)",
                (user_ids["admin"], item_ids[9], stamp(5, hour=9)),
            )
            conn.execute(
                "INSERT INTO audit_logs (actor_id, action, target_type, target_id, detail, created_at)"
                " VALUES (?, 'claim.approve', 'claim', ?, '通过申请，物品标记已归还', ?)",
                (user_ids["2024001"], item_ids[2], stamp(4, hour=10)),
            )

        total = conn.execute("SELECT COUNT(*) AS c FROM items").fetchone()["c"]
        print("演示数据已写入：{} 条物品，{} 个用户".format(total, len(USERS)))
        print("管理员 admin / admin123；学生 2024001 / 123456")


if __name__ == "__main__":
    main()
