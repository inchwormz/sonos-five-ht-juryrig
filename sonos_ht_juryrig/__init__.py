"""Jury-rig Sonos HT bonding: Five as primary + two Ones as surrounds.

Derived from reverse-engineering Sonos Desktop Controller 90.0.77070
(sclib-csharp.dll AddHTSatellite / RHTPrimaryZPCandidateEnumerator path).
"""

__version__ = "0.1.0"

from .channel_map import (
    CHANNEL_LEFT_REAR,
    CHANNEL_PRIMARY,
    CHANNEL_RIGHT_REAR,
    CHANNEL_SUB,
    build_ht_channel_map,
    parse_ht_channel_map,
)
from .eligibility import (
    OFFICIAL_HT_PRIMARIES,
    SURROUND_CAPABLE_MODELS,
    is_official_ht_primary,
    is_surround_capable_model,
    stock_app_would_offer_five_as_ht_primary,
)

__all__ = [
    "CHANNEL_LEFT_REAR",
    "CHANNEL_PRIMARY",
    "CHANNEL_RIGHT_REAR",
    "CHANNEL_SUB",
    "OFFICIAL_HT_PRIMARIES",
    "SURROUND_CAPABLE_MODELS",
    "build_ht_channel_map",
    "is_official_ht_primary",
    "is_surround_capable_model",
    "parse_ht_channel_map",
    "stock_app_would_offer_five_as_ht_primary",
    "__version__",
]
