# -*- coding: utf-8 -*-
"""状态机纯函数：只判断迁移是否合法，不访问数据库、不依赖 Flask。

所有状态变更都必须经过这里，HTTP 层与服务层不得自行赋值 status。
"""


class TransitionError(Exception):
    """当前状态不允许执行该动作。"""


ITEM_TRANSITIONS = {
    "open": {"submit_claim": "reserved", "close": "closed", "remove": "removed"},
    "reserved": {
        # 已有人申请时仍可继续接收其他用户的申请（每人限一条待审）
        "submit_claim": "reserved",
        "approve_claim": "returned",
        "release_claim": "open",
        "close": "closed",
        "remove": "removed",
    },
    "returned": {"remove": "removed"},
    "closed": {"remove": "removed"},
    # restore 的目标状态取 prev_status，见 next_item_status
    "removed": {"restore": None},
}

CLAIM_TRANSITIONS = {
    "pending": {"approve": "approved", "reject": "rejected", "cancel": "cancelled"},
    "approved": {},
    "rejected": {},
    "cancelled": {},
}


def next_item_status(current, action, prev_status=None):
    """返回迁移后的物品状态；非法迁移抛 TransitionError。"""
    rules = ITEM_TRANSITIONS.get(current)
    if not rules or action not in rules:
        raise TransitionError("item 状态 {} 不允许动作 {}".format(current, action))
    target = rules[action]
    if action == "restore":
        return prev_status or "open"
    return target


def next_claim_status(current, action):
    rules = CLAIM_TRANSITIONS.get(current)
    if not rules or action not in rules:
        raise TransitionError("claim 状态 {} 不允许动作 {}".format(current, action))
    return rules[action]
