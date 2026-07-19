"""HT primary / surround eligibility tables from controller binary RE.

Stock Sonos Desktop Controller 90.0.77070 uses RHTPrimaryZPCandidateEnumerator
to decide which players may be HT primaries. The product catalog includes Five
and One, but the HT primary enumerator only admits dedicated home-theater
products (Arc/Beam/Ray/Playbar/Playbase/Amp class). This module encodes that
decoded rule so the jury-rig can deliberately *bypass* it.
"""

from __future__ import annotations

# Model name suffixes as observed in SoCo SOUNDBARS and controller product
# strings (Playbar, Playbase, Beam, Beam SL, Arc, Arc Ultra, Ray, Amp).
# Matching is case-insensitive endswith / contains on normalized model names.
OFFICIAL_HT_PRIMARIES: frozenset[str] = frozenset(
    {
        "arc",
        "arc sl",
        "arc ultra",
        "beam",
        "beam sl",
        "playbase",
        "playbar",
        "ray",
        "sonos amp",
        "amp",
        "connect:amp",
    }
)

# Speakers the official docs/app allow as *surround satellites* when attached
# to a real HT primary. Two matching Ones are a documented surround pair.
SURROUND_CAPABLE_MODELS: frozenset[str] = frozenset(
    {
        "one",
        "sonos one",
        "one sl",
        "play:1",
        "play1",
        "era 100",
        "era 300",
        "five",  # Era/Five class can be surrounds for some HT primaries
        "sonos five",
        "play:5",
        "play5",
        "syphon",  # internal / variant names may appear
    }
)

# Explicit non-primaries the user cares about (music speakers with line-in).
MUSIC_LINEIN_SPEAKERS: frozenset[str] = frozenset(
    {
        "five",
        "sonos five",
        "play:5",
        "play5",
        "connect",
        "port",
    }
)


def _normalize_model(model_name: str | None) -> str:
    if not model_name:
        return ""
    s = model_name.strip().lower()
    # Strip common "sonos " prefix for comparisons.
    if s.startswith("sonos "):
        s = s[len("sonos ") :]
    return s


def is_official_ht_primary(model_name: str | None) -> bool:
    """Return True if stock RHTPrimaryZPCandidateEnumerator would admit model."""
    n = _normalize_model(model_name)
    if not n:
        return False
    if n in OFFICIAL_HT_PRIMARIES:
        return True
    return any(n.endswith(p) or n == p for p in OFFICIAL_HT_PRIMARIES)


def is_surround_capable_model(model_name: str | None) -> bool:
    """Return True if model is a known surround-satellite class (e.g. One)."""
    n = _normalize_model(model_name)
    if not n:
        return False
    if n in SURROUND_CAPABLE_MODELS:
        return True
    return any(n == p or n.endswith(p) for p in SURROUND_CAPABLE_MODELS)


def is_five_model(model_name: str | None) -> bool:
    n = _normalize_model(model_name)
    return n in {"five", "play:5", "play5"} or n.endswith("five")


def is_one_model(model_name: str | None) -> bool:
    n = _normalize_model(model_name)
    return n in {"one", "one sl", "play:1", "play1"} or n.endswith(" one") or n == "one"


def stock_app_would_offer_five_as_ht_primary(model_name: str | None = "Sonos Five") -> bool:
    """Decoded client rule: Five is never an HT primary in the stock app.

    Always False for Five-class models — this is the gate we jury-rig around.
    """
    if is_five_model(model_name):
        return False
    return is_official_ht_primary(model_name)


def stock_app_would_bond_surrounds_to_primary(
    primary_model: str | None,
    surround_model_a: str | None,
    surround_model_b: str | None,
) -> bool:
    """Whether the stock bonding wizard would allow this HT configuration."""
    if not is_official_ht_primary(primary_model):
        return False
    if not (
        is_surround_capable_model(surround_model_a)
        and is_surround_capable_model(surround_model_b)
    ):
        return False
    # Official rule: surrounds must be the same model family (One+One, not One+Five).
    a = _normalize_model(surround_model_a)
    b = _normalize_model(surround_model_b)
    def family(m: str) -> str:
        if m in {"one", "one sl", "play:1", "play1"} or "one" in m:
            return "one"
        if "era 100" in m:
            return "era100"
        if "era 300" in m:
            return "era300"
        if "five" in m or "play:5" in m or "play5" in m:
            return "five"
        return m

    return family(a) == family(b)
