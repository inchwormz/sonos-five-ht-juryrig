"""Tests for shipped ChannelMapSet builders (must drive real functions)."""

from __future__ import annotations

import pytest

from sonos_ht_juryrig.channel_map import (
    CHANNEL_LEFT_REAR,
    CHANNEL_PRIMARY,
    CHANNEL_RIGHT_REAR,
    build_ht_channel_map,
    parse_ht_channel_map,
    roles_from_channel_map,
)
from sonos_ht_juryrig.soap import build_add_ht_satellite_envelope


FIVE = "RINCON_000E58AAAAAA01400"
ONE_L = "RINCON_000E58BBBBBB01400"
ONE_R = "RINCON_000E58CCCCCC01400"
SUB = "RINCON_000E58DDDDDD01400"


def test_build_five_plus_two_ones_channel_map():
    cm = build_ht_channel_map(FIVE, ONE_L, ONE_R)
    assert cm == f"{FIVE}:LF,RF;{ONE_L}:LR;{ONE_R}:RR"
    roles = parse_ht_channel_map(cm)
    assert roles[FIVE] == CHANNEL_PRIMARY
    assert roles[ONE_L] == CHANNEL_LEFT_REAR
    assert roles[ONE_R] == CHANNEL_RIGHT_REAR


def test_build_with_sub():
    cm = build_ht_channel_map(FIVE, ONE_L, ONE_R, sub_uid=SUB)
    assert cm.endswith(f"{SUB}:SW")
    assert "LF,RF" in cm


def test_missing_primary_fails():
    with pytest.raises(ValueError, match="primary"):
        build_ht_channel_map("", ONE_L, ONE_R)


def test_missing_left_fails():
    with pytest.raises(ValueError, match="left"):
        build_ht_channel_map(FIVE, "", ONE_R)


def test_missing_right_fails():
    with pytest.raises(ValueError, match="right"):
        build_ht_channel_map(FIVE, ONE_L, "")


def test_duplicate_surrounds_fail():
    with pytest.raises(ValueError, match="distinct"):
        build_ht_channel_map(FIVE, ONE_L, ONE_L)


def test_primary_cannot_be_surround():
    with pytest.raises(ValueError, match="primary cannot also"):
        build_ht_channel_map(FIVE, FIVE, ONE_R)


def test_wrong_uid_prefix_fails():
    with pytest.raises(ValueError, match="RINCON_"):
        build_ht_channel_map("NOT_A_UID", ONE_L, ONE_R)


def test_parse_empty_fails():
    with pytest.raises(ValueError, match="empty"):
        parse_ht_channel_map("")


def test_parse_invalid_segment_fails():
    with pytest.raises(ValueError, match="invalid"):
        parse_ht_channel_map("no-colon-here")


def test_roles_from_map_roundtrip():
    cm = build_ht_channel_map(FIVE, ONE_L, ONE_R)
    roles = roles_from_channel_map(cm)
    assert roles.primary_uid == FIVE
    assert roles.left_surround_uid == ONE_L
    assert roles.right_surround_uid == ONE_R


def test_roles_from_map_missing_surround_fails():
    with pytest.raises(ValueError, match="LF,RF primary"):
        roles_from_channel_map(f"{FIVE}:LF,RF")


def test_soap_envelope_contains_action_and_map():
    cm = build_ht_channel_map(FIVE, ONE_L, ONE_R)
    env = build_add_ht_satellite_envelope(cm)
    assert "AddHTSatellite" in env
    # Live SCPD: argument is HTSatChanMapSet (not ChannelMapSet).
    assert "HTSatChanMapSet" in env
    assert cm in env
    assert "DeviceProperties:1" in env


def test_soap_envelope_rejects_empty_map():
    with pytest.raises(ValueError, match="channel_map"):
        build_add_ht_satellite_envelope("")
