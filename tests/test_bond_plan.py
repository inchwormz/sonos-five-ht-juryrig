"""Tests for bond plan construction (shipped plan_five_plus_ones_bond)."""

from __future__ import annotations

import pytest

from sonos_ht_juryrig.bond import PlayerRef, plan_five_plus_ones_bond
from sonos_ht_juryrig.channel_map import parse_ht_channel_map


def _p(uid: str, model: str, name: str = "x", ip: str = "127.0.0.1") -> PlayerRef:
    return PlayerRef(ip=ip, uid=uid, name=name, model_name=model)


def test_plan_targets_five_as_primary_and_ones_as_l_r():
    five = _p("RINCON_FIVE00000001400", "Sonos Five", "Living Five", "192.168.1.10")
    left = _p("RINCON_ONELEFT00001400", "Sonos One", "One L", "192.168.1.11")
    right = _p("RINCON_ONERIGHT0001400", "Sonos One", "One R", "192.168.1.12")
    plan = plan_five_plus_ones_bond(five, left, right)
    roles = parse_ht_channel_map(plan.channel_map)
    assert roles[five.uid] == "LF,RF"
    assert roles[left.uid] == "LR"
    assert roles[right.uid] == "RR"
    assert plan.stock_would_allow is False
    assert "reject" in plan.jury_rig_reason.lower() or "Five" in plan.jury_rig_reason
    assert plan.primary.uid == five.uid


def test_plan_requires_uids():
    five = _p("", "Sonos Five")
    left = _p("RINCON_ONELEFT00001400", "Sonos One")
    right = _p("RINCON_ONERIGHT0001400", "Sonos One")
    with pytest.raises(ValueError):
        plan_five_plus_ones_bond(five, left, right)
