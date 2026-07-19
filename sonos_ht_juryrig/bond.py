"""High-level HT bond flow: Five primary + two Ones as surrounds.

Bypasses stock RHTPrimaryZPCandidateEnumerator by constructing and sending
the same AddHTSatellite ChannelMapSet the desktop controller would after
the UI gate.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from .channel_map import build_ht_channel_map, parse_ht_channel_map
from .eligibility import (
    is_five_model,
    is_official_ht_primary,
    is_one_model,
    stock_app_would_bond_surrounds_to_primary,
    stock_app_would_offer_five_as_ht_primary,
)
from .soap import SoapResult, send_add_ht_satellite

log = logging.getLogger(__name__)


@dataclass
class PlayerRef:
    ip: str
    uid: str
    name: str
    model_name: str


@dataclass
class BondPlan:
    primary: PlayerRef
    left: PlayerRef
    right: PlayerRef
    channel_map: str
    stock_would_allow: bool
    jury_rig_reason: str


@dataclass
class BondAttemptResult:
    plan: BondPlan
    soap: SoapResult
    zone_state_snippet: str = ""
    line_in_switched: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.soap.ok


def plan_five_plus_ones_bond(
    primary: PlayerRef,
    left: PlayerRef,
    right: PlayerRef,
) -> BondPlan:
    """Build bond plan; deliberately allows Five even though stock app refuses."""
    if not primary.uid or not left.uid or not right.uid:
        raise ValueError("primary and both surrounds require UIDs")
    channel_map = build_ht_channel_map(primary.uid, left.uid, right.uid)
    stock_ok = stock_app_would_bond_surrounds_to_primary(
        primary.model_name, left.model_name, right.model_name
    )
    five_as_primary_stock = stock_app_would_offer_five_as_ht_primary(primary.model_name)
    reasons = []
    if is_five_model(primary.model_name) or not is_official_ht_primary(primary.model_name):
        reasons.append(
            f"stock RHTPrimaryZPCandidateEnumerator would reject primary "
            f"{primary.model_name!r}; jury-rig forces ChannelMapSet anyway"
        )
    if not five_as_primary_stock and is_five_model(primary.model_name):
        reasons.append("Five is not an official HT primary in controller 90.0.77070")
    if not reasons:
        reasons.append("configuration matches official HT rules; still using decoded SOAP path")
    return BondPlan(
        primary=primary,
        left=left,
        right=right,
        channel_map=channel_map,
        stock_would_allow=stock_ok,
        jury_rig_reason="; ".join(reasons),
    )


def execute_bond(plan: BondPlan, *, timeout: float = 15.0) -> BondAttemptResult:
    """Send AddHTSatellite to the primary player IP."""
    notes = [
        f"target primary={plan.primary.name} ({plan.primary.model_name}) "
        f"ip={plan.primary.ip} uid={plan.primary.uid}",
        f"left surround={plan.left.name} ({plan.left.model_name}) uid={plan.left.uid}",
        f"right surround={plan.right.name} ({plan.right.model_name}) uid={plan.right.uid}",
        f"ChannelMapSet={plan.channel_map}",
        f"stock_would_allow={plan.stock_would_allow}",
        f"jury_rig={plan.jury_rig_reason}",
    ]
    log.info("AddHTSatellite -> %s map=%s", plan.primary.ip, plan.channel_map)
    soap = send_add_ht_satellite(plan.primary.ip, plan.channel_map, timeout=timeout)
    if soap.ok:
        notes.append("SOAP AddHTSatellite succeeded (HTTP 200, no UPnP error)")
    else:
        notes.append(
            f"SOAP rejected: status={soap.status_code} "
            f"errorCode={soap.error_code} errorDescription={soap.error_description}"
        )
    return BondAttemptResult(plan=plan, soap=soap, notes=notes)


def switch_to_line_in(primary_ip: str, primary_uid: str, timeout: float = 10.0) -> bool:
    """Point AVTransport at line-in (movie/AUX path on Five)."""
    import requests
    from xml.sax.saxutils import escape

    uri = f"x-rincon-stream:{primary_uid}"
    envelope = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
        's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
        "<s:Body>"
        '<u:SetAVTransportURI xmlns:u="urn:schemas-upnp-org:service:AVTransport:1">'
        "<InstanceID>0</InstanceID>"
        f"<CurrentURI>{escape(uri)}</CurrentURI>"
        "<CurrentURIMetaData></CurrentURIMetaData>"
        "</u:SetAVTransportURI>"
        "</s:Body></s:Envelope>"
    )
    url = f"http://{primary_ip}:1400/MediaRenderer/AVTransport/Control"
    headers = {
        "Content-Type": 'text/xml; charset="utf-8"',
        "SOAPAction": '"urn:schemas-upnp-org:service:AVTransport:1#SetAVTransportURI"',
    }
    try:
        r = requests.post(url, data=envelope.encode("utf-8"), headers=headers, timeout=timeout)
        return r.status_code == 200
    except requests.RequestException:
        return False


def fetch_zone_group_state(ip: str, timeout: float = 10.0) -> str:
    import requests

    envelope = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
        's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
        "<s:Body>"
        '<u:GetZoneGroupState xmlns:u="urn:schemas-upnp-org:service:ZoneGroupTopology:1">'
        "</u:GetZoneGroupState>"
        "</s:Body></s:Envelope>"
    )
    url = f"http://{ip}:1400/ZoneGroupTopology/Control"
    headers = {
        "Content-Type": 'text/xml; charset="utf-8"',
        "SOAPAction": (
            '"urn:schemas-upnp-org:service:ZoneGroupTopology:1#GetZoneGroupState"'
        ),
    }
    try:
        r = requests.post(url, data=envelope.encode("utf-8"), headers=headers, timeout=timeout)
        return r.text
    except requests.RequestException as exc:
        return f"ERROR: {exc}"


def discover_players(timeout: float = 5.0) -> list[PlayerRef]:
    """Discover Sonos players via SoCo (UPnP)."""
    try:
        import soco
    except ImportError as exc:
        raise RuntimeError("soco is required for discovery; pip install soco") from exc

    devices = list(soco.discover(timeout=timeout) or [])
    if not devices:
        return []
    # Expand via topology from first device
    seed = devices[0]
    zones = list(seed.all_zones)
    out: list[PlayerRef] = []
    seen: set[str] = set()
    for z in zones:
        try:
            info = z.get_speaker_info()
            uid = z.uid
            if uid in seen:
                continue
            seen.add(uid)
            out.append(
                PlayerRef(
                    ip=z.ip_address,
                    uid=uid,
                    name=z.player_name or info.get("zone_name") or uid,
                    model_name=info.get("model_name") or "",
                )
            )
        except Exception as exc:  # noqa: BLE001 — discovery must be robust
            log.warning("skip zone %s: %s", z, exc)
    return out


def find_five_and_ones(players: list[PlayerRef]) -> tuple[PlayerRef, PlayerRef, PlayerRef]:
    fives = [p for p in players if is_five_model(p.model_name)]
    ones = [p for p in players if is_one_model(p.model_name)]
    if not fives:
        raise LookupError(
            "No Sonos Five found on the network. "
            f"Seen models: {[p.model_name for p in players]}"
        )
    if len(ones) < 2:
        raise LookupError(
            f"Need two Sonos Ones as surrounds; found {len(ones)}. "
            f"Seen: {[(p.name, p.model_name) for p in players]}"
        )
    # Deterministic: sort Ones by name then UID for L/R assignment
    ones_sorted = sorted(ones, key=lambda p: (p.name, p.uid))
    return fives[0], ones_sorted[0], ones_sorted[1]


def describe_channel_roles(channel_map: str) -> dict[str, str]:
    return parse_ht_channel_map(channel_map)
