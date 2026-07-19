"""CLI entry point: jury-rig Five + two Ones as HT primary + surrounds.

Usage:
  python -m sonos_ht_juryrig                 # auto-discover Five + two Ones
  python -m sonos_ht_juryrig --dry-run       # build payload only
  python -m sonos_ht_juryrig --primary-ip … --primary-uid … \\
      --left-uid … --right-uid …             # explicit UIDs
  python -m sonos_ht_juryrig --demo-payload  # emit canonical Five+Ones map
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

from . import __version__
from .bond import (
    BondPlan,
    PlayerRef,
    discover_players,
    execute_bond,
    fetch_zone_group_state,
    find_five_and_ones,
    plan_five_plus_ones_bond,
    switch_to_line_in,
)
from .channel_map import build_ht_channel_map, parse_ht_channel_map
from .capabilities import summarize_player
from .eligibility import (
    is_official_ht_primary,
    stock_app_would_offer_five_as_ht_primary,
)
from .soap import build_add_ht_satellite_envelope


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )


def _print_plan(plan: BondPlan) -> None:
    print("=== HT bond plan (jury-rig) ===")
    print(f"primary:  {plan.primary.name} | {plan.primary.model_name}")
    print(f"          ip={plan.primary.ip} uid={plan.primary.uid}")
    print(f"left:     {plan.left.name} | {plan.left.model_name} uid={plan.left.uid}")
    print(f"right:    {plan.right.name} | {plan.right.model_name} uid={plan.right.uid}")
    print(f"ChannelMapSet: {plan.channel_map}")
    print(f"stock_would_allow: {plan.stock_would_allow}")
    print(f"jury_rig: {plan.jury_rig_reason}")
    print("roles:", json.dumps(parse_ht_channel_map(plan.channel_map), indent=2))


def build_demo_payload() -> dict:
    """Canonical payload for Five + two Ones (synthetic UIDs for offline demo)."""
    primary = "RINCON_000E58A1B2C301400"
    left = "RINCON_000E58D4E5F601400"
    right = "RINCON_000E58AABBCC01400"
    channel_map = build_ht_channel_map(primary, left, right)
    envelope = build_add_ht_satellite_envelope(channel_map)
    return {
        "version": __version__,
        "re_binary": "Sonos Desktop Controller 90.0.77070",
        "action": "AddHTSatellite",
        "service": "urn:schemas-upnp-org:service:DeviceProperties:1",
        "primary_role": "LF,RF",
        "left_role": "LR",
        "right_role": "RR",
        "primary_model": "Sonos Five",
        "surround_model": "Sonos One",
        "stock_app_would_offer_five_as_ht_primary": stock_app_would_offer_five_as_ht_primary(
            "Sonos Five"
        ),
        "channel_map": channel_map,
        "soap_envelope": envelope,
        "roles": parse_ht_channel_map(channel_map),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sonos_ht_juryrig",
        description=(
            "Jury-rig Sonos HT bonding: treat a Sonos Five as soundbar primary "
            "with two Sonos Ones as LR/RR surrounds (bypasses stock controller "
            "RHTPrimaryZPCandidateEnumerator gate)."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Build ChannelMapSet and SOAP envelope only; do not POST",
    )
    parser.add_argument(
        "--demo-payload",
        action="store_true",
        help="Print canonical Five+Ones payload (no network)",
    )
    parser.add_argument("--primary-ip", help="Primary speaker IP (Five)")
    parser.add_argument("--primary-uid", help="Primary RINCON_ UID")
    parser.add_argument("--primary-name", default="Five", help="Primary display name")
    parser.add_argument("--primary-model", default="Sonos Five")
    parser.add_argument("--left-ip", default="", help="Left surround IP (optional)")
    parser.add_argument("--left-uid", help="Left surround RINCON_ UID")
    parser.add_argument("--left-name", default="One Left")
    parser.add_argument("--left-model", default="Sonos One")
    parser.add_argument("--right-ip", default="", help="Right surround IP (optional)")
    parser.add_argument("--right-uid", help="Right surround RINCON_ UID")
    parser.add_argument("--right-name", default="One Right")
    parser.add_argument("--right-model", default="Sonos One")
    parser.add_argument(
        "--line-in",
        action="store_true",
        help="After bond attempt, switch primary to line-in (x-rincon-stream)",
    )
    parser.add_argument(
        "--discover-timeout",
        type=float,
        default=5.0,
        help="UPnP discovery timeout seconds",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        help="Append full attempt log to this path",
    )
    parser.add_argument(
        "--state-file",
        type=Path,
        help="Write zone group state XML after attempt",
    )
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="Run bond attempt N times (default 1)",
    )
    args = parser.parse_args(argv)
    _configure_logging(args.verbose)

    if args.demo_payload:
        payload = build_demo_payload()
        print(json.dumps(payload, indent=2))
        return 0

    # Resolve players
    if args.primary_ip and args.primary_uid and args.left_uid and args.right_uid:
        primary = PlayerRef(
            ip=args.primary_ip,
            uid=args.primary_uid,
            name=args.primary_name,
            model_name=args.primary_model,
        )
        left = PlayerRef(
            ip=args.left_ip or "",
            uid=args.left_uid,
            name=args.left_name,
            model_name=args.left_model,
        )
        right = PlayerRef(
            ip=args.right_ip or "",
            uid=args.right_uid,
            name=args.right_name,
            model_name=args.right_model,
        )
    else:
        print("Discovering Sonos players…")
        players = discover_players(timeout=args.discover_timeout)
        if not players:
            print(
                "ERROR: no Sonos players discovered on the LAN.",
                file=sys.stderr,
            )
            return 2
        print(f"Found {len(players)} player(s):")
        for p in players:
            flag = " [official HT primary]" if is_official_ht_primary(p.model_name) else ""
            cap = summarize_player(p.ip)
            ht_flag = ""
            if cap.get("ok"):
                ht_flag = (
                    " [device HT_PLAYBACK]"
                    if cap.get("is_ht_primary_capable")
                    else " [no device HT_PLAYBACK]"
                )
                print(
                    f"  - {p.name}: {p.model_name} @ {p.ip} {p.uid}{flag}{ht_flag} "
                    f"caps={cap.get('capabilities')}"
                )
            else:
                print(f"  - {p.name}: {p.model_name} @ {p.ip} {p.uid}{flag}")
        try:
            primary, left, right = find_five_and_ones(players)
        except LookupError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            print(
                "Tip: pass --primary-ip/--primary-uid/--left-uid/--right-uid "
                "explicitly, or power on the Five and both Ones.",
                file=sys.stderr,
            )
            # Still emit a dry demo map for offline verification of builders
            if args.dry_run:
                print("\n--dry-run with demo Five+Ones payload:")
                print(json.dumps(build_demo_payload(), indent=2))
                return 0
            return 3

    plan = plan_five_plus_ones_bond(primary, left, right)
    _print_plan(plan)
    envelope = build_add_ht_satellite_envelope(plan.channel_map)
    print("\n=== SOAP envelope (AddHTSatellite) ===")
    print(envelope)

    if args.dry_run:
        print("\nDry-run only; not POSTing.")
        return 0

    exit_code = 0
    for attempt in range(1, max(1, args.repeat) + 1):
        print(f"\n=== Bond attempt {attempt}/{args.repeat} ===")
        result = execute_bond(plan)
        for note in result.notes:
            print(f"  {note}")
        print(f"  HTTP {result.soap.status_code} ok={result.soap.ok}")
        if result.soap.body:
            body_preview = result.soap.body[:1500]
            print(f"  response body preview:\n{body_preview}")
        if args.line_in:
            switched = switch_to_line_in(plan.primary.ip, plan.primary.uid)
            result.line_in_switched = switched
            print(f"  line-in switch: {switched}")
        zgs = fetch_zone_group_state(plan.primary.ip)
        result.zone_state_snippet = zgs[:4000]
        if args.state_file:
            state_path = args.state_file
            if args.repeat > 1:
                state_path = state_path.with_name(
                    f"{state_path.stem}-{attempt}{state_path.suffix}"
                )
            state_path.write_text(zgs, encoding="utf-8")
            print(f"  wrote zone state -> {state_path}")
        if "HTSatChanMapSet" in zgs:
            # extract attribute roughly
            idx = zgs.find("HTSatChanMapSet")
            print(f"  topology HT fragment: {zgs[idx : idx + 300]}")
        if args.log_file:
            log_path = args.log_file
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(f"\n===== attempt {attempt} @ {time.strftime('%Y-%m-%dT%H:%M:%S')} =====\n")
                for note in result.notes:
                    fh.write(note + "\n")
                fh.write(f"status={result.soap.status_code} ok={result.soap.ok}\n")
                fh.write(f"errorCode={result.soap.error_code}\n")
                fh.write(f"errorDescription={result.soap.error_description}\n")
                fh.write(f"url={result.soap.url}\n")
                fh.write(f"soap_action={result.soap.soap_action}\n")
                fh.write("--- request ---\n")
                fh.write(result.soap.request_envelope + "\n")
                fh.write("--- response ---\n")
                fh.write(result.soap.body + "\n")
                fh.write("--- zone state ---\n")
                fh.write(zgs[:8000] + "\n")
            print(f"  appended log -> {log_path}")
        if not result.ok:
            exit_code = 1
        if attempt < args.repeat:
            time.sleep(1.0)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
