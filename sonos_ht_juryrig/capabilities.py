"""Read Sonos /info discovery capabilities (device-side HT flags).

Live Arc /info exposes capabilities including HT_PLAYBACK, HT_SOURCE, HDMI.
Music speakers (Five/One) do not advertise HT_PLAYBACK as HT primary in the
official Control API model — used to distinguish client UI gates from device
capability. Requires a reachable player HTTP :1400.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

HT_PRIMARY_CAPABILITIES = frozenset(
    {
        "HT_PLAYBACK",
        "HT_POWER_STATE",
    }
)
HT_SOURCE_FEATURES = frozenset(
    {
        "HT_SOURCE",
        "HDMI_EARC",
        "HDMI_ARC",
    }
)


def fetch_discovery_info(ip: str, timeout: float = 5.0) -> dict[str, Any]:
    """GET http://ip:1400/info JSON (local discoveryInfo)."""
    url = f"http://{ip}:1400/info"
    req = Request(url, headers={"User-Agent": "sonos-ht-juryrig/0.1"})
    with urlopen(req, timeout=timeout) as resp:  # noqa: S310 — local LAN only
        return json.loads(resp.read().decode("utf-8"))


def extract_capabilities(info: dict[str, Any]) -> set[str]:
    device = info.get("device") or {}
    caps = device.get("capabilities") or []
    return {str(c) for c in caps}


def extract_feature_names(info: dict[str, Any]) -> set[str]:
    device = info.get("device") or {}
    feats = device.get("deviceFeatures") or []
    names: set[str] = set()
    for f in feats:
        if isinstance(f, dict) and f.get("name"):
            names.add(str(f["name"]))
        elif isinstance(f, str):
            names.add(f)
    return names


def is_device_ht_primary_capable(info: dict[str, Any]) -> bool:
    """True if /info advertises HT primary playback capabilities."""
    caps = extract_capabilities(info)
    return bool(caps & HT_PRIMARY_CAPABILITIES)


def summarize_player(ip: str, timeout: float = 5.0) -> dict[str, Any]:
    """Fetch /info and return a compact capability summary."""
    try:
        info = fetch_discovery_info(ip, timeout=timeout)
    except (URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        return {"ip": ip, "ok": False, "error": str(exc)}
    device = info.get("device") or {}
    caps = extract_capabilities(info)
    feats = extract_feature_names(info)
    return {
        "ip": ip,
        "ok": True,
        "id": device.get("id") or info.get("playerId"),
        "name": device.get("name"),
        "model": device.get("model"),
        "modelDisplayName": device.get("modelDisplayName"),
        "capabilities": sorted(caps),
        "features": sorted(feats),
        "is_ht_primary_capable": is_device_ht_primary_capable(info),
        "has_ht_source_feature": bool(feats & HT_SOURCE_FEATURES),
        "softwareVersion": device.get("softwareVersion"),
    }
