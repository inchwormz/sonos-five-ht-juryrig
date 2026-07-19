"""HT ChannelMapSet builders decoded from controller binary + live ZGT.

Binary evidence (sclib-csharp.dll 90.0.77070):
  - AddHTSatellite + ChannelMapSet argument
  - LF,RF tokens adjacent to AddHTSatellite / RAddHTSatellitesOp

Live ZoneGroupState on a bonded Arc:
  HTSatChanMapSet="RINCON_<p>:LF,RF;RINCON_<l>:LR;RINCON_<r>:RR;RINCON_<s>:SW"

SoCo open knowledge (cross-check only) uses the same tokens; order on wire
from live ZGT is primary, then LR, then RR, optional SW.
"""

from __future__ import annotations

from dataclasses import dataclass

CHANNEL_PRIMARY = "LF,RF"
CHANNEL_LEFT_REAR = "LR"
CHANNEL_RIGHT_REAR = "RR"
CHANNEL_SUB = "SW"

_VALID_CHANNELS = frozenset(
    {CHANNEL_PRIMARY, CHANNEL_LEFT_REAR, CHANNEL_RIGHT_REAR, CHANNEL_SUB, "LF", "RF"}
)


@dataclass(frozen=True)
class HtBondRoles:
    """Roles for a home-theater bond request."""

    primary_uid: str
    left_surround_uid: str
    right_surround_uid: str
    sub_uid: str | None = None

    def validate(self) -> None:
        if not self.primary_uid:
            raise ValueError("primary_uid is required")
        if not self.left_surround_uid:
            raise ValueError("left_surround_uid is required")
        if not self.right_surround_uid:
            raise ValueError("right_surround_uid is required")
        if self.left_surround_uid == self.right_surround_uid:
            raise ValueError("left and right surrounds must be distinct UIDs")
        if self.primary_uid in {self.left_surround_uid, self.right_surround_uid}:
            raise ValueError("primary cannot also be a surround")
        if self.sub_uid and self.sub_uid in {
            self.primary_uid,
            self.left_surround_uid,
            self.right_surround_uid,
        }:
            raise ValueError("sub_uid collides with primary or surround")
        for label, uid in (
            ("primary_uid", self.primary_uid),
            ("left_surround_uid", self.left_surround_uid),
            ("right_surround_uid", self.right_surround_uid),
        ):
            if not uid.startswith("RINCON_"):
                raise ValueError(f"{label} must be a RINCON_ UID, got {uid!r}")


def build_ht_channel_map(
    primary_uid: str,
    left_surround_uid: str,
    right_surround_uid: str,
    sub_uid: str | None = None,
) -> str:
    """Build ChannelMapSet for AddHTSatellite (Five primary + two surrounds).

    Raises ValueError on missing primary, wrong role count, or bad UIDs.
    """
    roles = HtBondRoles(
        primary_uid=primary_uid,
        left_surround_uid=left_surround_uid,
        right_surround_uid=right_surround_uid,
        sub_uid=sub_uid,
    )
    roles.validate()
    parts = [
        f"{roles.primary_uid}:{CHANNEL_PRIMARY}",
        f"{roles.left_surround_uid}:{CHANNEL_LEFT_REAR}",
        f"{roles.right_surround_uid}:{CHANNEL_RIGHT_REAR}",
    ]
    if roles.sub_uid:
        parts.append(f"{roles.sub_uid}:{CHANNEL_SUB}")
    return ";".join(parts)


def parse_ht_channel_map(channel_map: str) -> dict[str, str]:
    """Parse ChannelMapSet into {uid: channel_role}."""
    if not channel_map or not channel_map.strip():
        raise ValueError("channel_map is empty")
    out: dict[str, str] = {}
    for part in channel_map.split(";"):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            raise ValueError(f"invalid channel map segment: {part!r}")
        uid, role = part.split(":", 1)
        uid = uid.strip()
        role = role.strip()
        if not uid or not role:
            raise ValueError(f"invalid channel map segment: {part!r}")
        out[uid] = role
    if not out:
        raise ValueError("channel_map parsed to no roles")
    return out


def roles_from_channel_map(channel_map: str) -> HtBondRoles:
    """Inverse of build_ht_channel_map (requires LF,RF + LR + RR)."""
    parsed = parse_ht_channel_map(channel_map)
    primary = left = right = sub = None
    for uid, role in parsed.items():
        if role == CHANNEL_PRIMARY:
            primary = uid
        elif role == CHANNEL_LEFT_REAR:
            left = uid
        elif role == CHANNEL_RIGHT_REAR:
            right = uid
        elif role == CHANNEL_SUB:
            sub = uid
    if not primary or not left or not right:
        raise ValueError(
            "channel map must include LF,RF primary and LR/RR surrounds; "
            f"got {parsed!r}"
        )
    return HtBondRoles(primary, left, right, sub)
