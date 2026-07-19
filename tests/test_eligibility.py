"""Tests for RE-derived eligibility rules (shipped module)."""

from __future__ import annotations

from sonos_ht_juryrig.eligibility import (
    is_five_model,
    is_official_ht_primary,
    is_one_model,
    is_surround_capable_model,
    stock_app_would_bond_surrounds_to_primary,
    stock_app_would_offer_five_as_ht_primary,
)


def test_five_is_not_official_ht_primary():
    assert is_official_ht_primary("Sonos Five") is False
    assert is_official_ht_primary("Five") is False
    assert stock_app_would_offer_five_as_ht_primary("Sonos Five") is False


def test_arc_beam_playbar_are_official_ht_primaries():
    for m in ("Sonos Arc", "Arc Ultra", "Beam", "Playbar", "Playbase", "Ray", "Sonos Amp"):
        assert is_official_ht_primary(m) is True, m


def test_ones_are_surround_capable():
    assert is_surround_capable_model("Sonos One") is True
    assert is_surround_capable_model("One SL") is True
    assert is_one_model("Sonos One") is True


def test_stock_would_bond_ones_to_arc_not_to_five():
    assert stock_app_would_bond_surrounds_to_primary("Sonos Arc", "Sonos One", "Sonos One")
    assert (
        stock_app_would_bond_surrounds_to_primary("Sonos Five", "Sonos One", "Sonos One")
        is False
    )


def test_stock_rejects_mismatched_surround_models():
    assert (
        stock_app_would_bond_surrounds_to_primary("Beam", "Sonos One", "Era 100") is False
    )


def test_is_five_model():
    assert is_five_model("Sonos Five") is True
    assert is_five_model("Sonos One") is False
