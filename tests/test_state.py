# -*- coding: utf-8 -*-
"""状态机纯函数：AC-5 ~ AC-8 的底层约束。"""

import pytest

from app import state


def test_submit_claim_moves_open_to_reserved():
    assert state.next_item_status("open", "submit_claim") == "reserved"


def test_approve_claim_moves_reserved_to_returned():
    assert state.next_item_status("reserved", "approve_claim") == "returned"


def test_release_claim_returns_to_open():
    assert state.next_item_status("reserved", "release_claim") == "open"


def test_close_from_open_and_reserved():
    assert state.next_item_status("open", "close") == "closed"
    assert state.next_item_status("reserved", "close") == "closed"


def test_restore_uses_prev_status():
    assert state.next_item_status("removed", "restore", "returned") == "returned"
    assert state.next_item_status("removed", "restore", None) == "open"


@pytest.mark.parametrize(
    "current,action",
    [
        ("returned", "submit_claim"),
        ("returned", "approve_claim"),
        ("closed", "release_claim"),
        ("removed", "close"),
        ("open", "approve_claim"),
    ],
)
def test_illegal_item_transitions_raise(current, action):
    with pytest.raises(state.TransitionError):
        state.next_item_status(current, action)


def test_claim_transitions():
    assert state.next_claim_status("pending", "approve") == "approved"
    assert state.next_claim_status("pending", "reject") == "rejected"
    assert state.next_claim_status("pending", "cancel") == "cancelled"
    with pytest.raises(state.TransitionError):
        state.next_claim_status("approved", "reject")
