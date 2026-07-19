"""SOAP builders / senders for DeviceProperties.AddHTSatellite.

Decoded from Sonos Desktop Controller 90.0.77070 (sclib-csharp.dll):
  service: urn:schemas-upnp-org:service:DeviceProperties:1
  action:  AddHTSatellite
  symbols: ChannelMapSet / HTSatChanMapSet / LF,RF

Live DeviceProperties SCPD (firmware 95.1, Arc) confirms the *in* argument
name for AddHTSatellite is **HTSatChanMapSet** (not ChannelMapSet — that
name is used by AddBondedZones / stereo pair). Using the wrong arg yields
UPnP 402 Invalid Args.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any
from xml.sax.saxutils import escape

import requests

DEVICE_PROPERTIES_NS = "urn:schemas-upnp-org:service:DeviceProperties:1"
SOAP_ENV_NS = "http://schemas.xmlsoap.org/soap/envelope/"
DEVICE_PROPERTIES_CONTROL_PATH = "/DeviceProperties/Control"
DEFAULT_PORT = 1400
# Argument name from live SCPD AddHTSatellite action (DeviceProperties1.xml).
ADD_HT_SATELLITE_ARG = "HTSatChanMapSet"


def build_add_ht_satellite_envelope(channel_map: str) -> str:
    """Return SOAP envelope body for AddHTSatellite (HTSatChanMapSet arg)."""
    if not channel_map or ":" not in channel_map:
        raise ValueError("channel_map must be a non-empty HTSatChanMapSet string")
    cm = escape(channel_map)
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        f'<s:Envelope xmlns:s="{SOAP_ENV_NS}" '
        's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
        "<s:Body>"
        f'<u:AddHTSatellite xmlns:u="{DEVICE_PROPERTIES_NS}">'
        f"<{ADD_HT_SATELLITE_ARG}>{cm}</{ADD_HT_SATELLITE_ARG}>"
        "</u:AddHTSatellite>"
        "</s:Body>"
        "</s:Envelope>"
    )


def build_remove_ht_satellite_envelope(sat_room_uuid: str) -> str:
    if not sat_room_uuid:
        raise ValueError("sat_room_uuid is required")
    uid = escape(sat_room_uuid)
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        f'<s:Envelope xmlns:s="{SOAP_ENV_NS}" '
        's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
        "<s:Body>"
        f'<u:RemoveHTSatellite xmlns:u="{DEVICE_PROPERTIES_NS}">'
        f"<SatRoomUUID>{uid}</SatRoomUUID>"
        "</u:RemoveHTSatellite>"
        "</s:Body>"
        "</s:Envelope>"
    )


def control_url(ip_address: str, port: int = DEFAULT_PORT) -> str:
    return f"http://{ip_address}:{port}{DEVICE_PROPERTIES_CONTROL_PATH}"


@dataclass
class SoapResult:
    ok: bool
    status_code: int
    body: str
    error_code: str | None = None
    error_description: str | None = None
    request_envelope: str = ""
    url: str = ""
    soap_action: str = ""


def _parse_upnp_error(body: str) -> tuple[str | None, str | None]:
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return None, None
    code = desc = None
    for el in root.iter():
        tag = el.tag.split("}")[-1] if "}" in el.tag else el.tag
        if tag == "errorCode" and el.text:
            code = el.text.strip()
        elif tag == "errorDescription" and el.text:
            desc = el.text.strip()
    return code, desc


def send_soap(
    ip_address: str,
    envelope: str,
    action: str,
    *,
    timeout: float = 10.0,
    port: int = DEFAULT_PORT,
    session: requests.Session | None = None,
) -> SoapResult:
    """POST a DeviceProperties SOAP action to a player."""
    url = control_url(ip_address, port)
    soap_action = f'"{DEVICE_PROPERTIES_NS}#{action}"'
    headers = {
        "Content-Type": 'text/xml; charset="utf-8"',
        "SOAPAction": soap_action,
    }
    sess = session or requests.Session()
    try:
        resp = sess.post(url, data=envelope.encode("utf-8"), headers=headers, timeout=timeout)
        body = resp.text
        code, desc = _parse_upnp_error(body) if resp.status_code >= 400 else (None, None)
        # UPnP often returns HTTP 500 with UPnPError body
        if resp.status_code == 200 and "UPnPError" in body:
            code, desc = _parse_upnp_error(body)
        ok = resp.status_code == 200 and code is None
        return SoapResult(
            ok=ok,
            status_code=resp.status_code,
            body=body,
            error_code=code,
            error_description=desc,
            request_envelope=envelope,
            url=url,
            soap_action=soap_action,
        )
    except requests.RequestException as exc:
        return SoapResult(
            ok=False,
            status_code=0,
            body=str(exc),
            error_code="TRANSPORT",
            error_description=str(exc),
            request_envelope=envelope,
            url=url,
            soap_action=soap_action,
        )


def send_add_ht_satellite(
    primary_ip: str,
    channel_map: str,
    **kwargs: Any,
) -> SoapResult:
    envelope = build_add_ht_satellite_envelope(channel_map)
    return send_soap(primary_ip, envelope, "AddHTSatellite", **kwargs)


def send_remove_ht_satellite(
    primary_ip: str,
    sat_room_uuid: str,
    **kwargs: Any,
) -> SoapResult:
    envelope = build_remove_ht_satellite_envelope(sat_room_uuid)
    return send_soap(primary_ip, envelope, "RemoveHTSatellite", **kwargs)
