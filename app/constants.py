# -*- coding: utf-8 -*-
"""枚举与中文标签：所有状态字面量集中在此，视图、服务与模板共用。"""

KINDS = {"lost": "寻物启事", "found": "招领启事"}

CATEGORIES = ["证件卡片", "电子设备", "书籍资料", "衣物配饰", "钥匙", "钱包箱包", "运动器材", "其他"]

CAMPUSES = ["东校区", "西校区", "南校区", "北校区"]

ITEM_STATUS = {
    "open": "进行中",
    "reserved": "待交接",
    "returned": "已归还",
    "closed": "已关闭",
    "removed": "已下架",
}

CLAIM_STATUS = {
    "pending": "待审核",
    "approved": "已通过",
    "rejected": "已驳回",
    "cancelled": "已撤回",
}

REPORT_STATUS = {
    "pending": "待处理",
    "removed": "已下架",
    "dismissed": "已驳回",
}

REPORT_REASONS = ["虚假信息", "违规内容", "广告骚扰", "物品已归还", "其他"]

# 徽标颜色后缀，对应 style.css 中的 .st-xxx
STATUS_CLASS = {
    "open": "st-open",
    "reserved": "st-reserved",
    "returned": "st-returned",
    "closed": "st-closed",
    "removed": "st-removed",
}

# 详情/看板中使用的状态色（与 style.css 保持同一组色值）
STATUS_COLOR = {
    "returned": "#2f9e73",
    "open": "#4ba3bd",
    "reserved": "#c9762a",
    "closed": "#9aa7b6",
    "removed": "#d5dde5",
}

CATEGORY_ICON = {
    "证件卡片": "🪪",
    "电子设备": "🎧",
    "书籍资料": "📚",
    "衣物配饰": "🧥",
    "钥匙": "🔑",
    "钱包箱包": "👛",
    "运动器材": "🏸",
    "其他": "📦",
}
