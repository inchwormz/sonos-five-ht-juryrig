# Sonos Five HT jury-rig

**Works on macOS and Windows** (Python 3.10+).

Turns a **Sonos Five** (line-in / AUX movie path) into a home-theater **primary** with **two Sonos Ones** as left/right **surrounds**, by bypassing the stock Sonos controller eligibility gate.

> **Important:** Your Mac must be on the **same LAN / Wi‑Fi as the Sonos speakers** (not only Tailscale to another PC). Discovery and UPnP bonding are local network protocols.

## Why the stock app refuses this

Reverse-engineering of **Sonos Desktop Controller 90.0.77070** (`sclib-csharp.dll`) shows:

1. Bonding wizard uses `RHTPrimaryZPCandidateEnumerator` — only Arc / Beam / Ray / Playbar / Playbase / Amp class devices are HT primaries.
2. **Five is in the product catalog** but is **not** an HT primary candidate, so the UI never offers “add surrounds to Five.”
3. After a successful gate, the app would call UPnP  
   `DeviceProperties:1#AddHTSatellite` with **`HTSatChanMapSet`**  
   `RINCON_<primary>:LF,RF;RINCON_<left>:LR;RINCON_<right>:RR`.

See [`re/RE_RECEIPT.md`](re/RE_RECEIPT.md).

## What this tool does

- Builds that same HT channel map for **Five + two Ones** (jury-rig).
- POSTs `AddHTSatellite` to the Five (no stock UI).
- Optionally switches the Five to **line-in** (`x-rincon-stream:…`) for TV/AUX.
- Logs SOAP success **or** a durable UPnP/firmware rejection (fail-loud).

> If firmware rejects Five as HT primary (e.g. UPnP **401** on non-`HT_PLAYBACK` devices), client-only jury-rig cannot create real surrounds. The tool records the rejection so client vs firmware is distinguishable.

## Mac install

```bash
# clone
git clone https://github.com/inchwormz/sonos-five-ht-juryrig.git
cd sonos-five-ht-juryrig

# Python 3.10+ (Homebrew if needed: brew install python)
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -e ".[dev]"
```

## Mac usage (with your Five + two Ones on the same Wi‑Fi)

```bash
source .venv/bin/activate

# 1) Sanity: no network needed
python -m sonos_ht_juryrig --demo-payload

# 2) Discover what the Mac can see
python -m sonos_ht_juryrig --dry-run

# 3) Live bond (auto-finds Five + two Ones)
python -m sonos_ht_juryrig --line-in --repeat 2 \
  --log-file bond.log --state-file zone.xml

# Or explicit IPs/UIDs if auto-discover misses them:
python -m sonos_ht_juryrig \
  --primary-ip 192.168.x.x --primary-uid RINCON_…01400 --primary-model "Sonos Five" \
  --left-uid RINCON_…01400 --left-model "Sonos One" \
  --right-uid RINCON_…01400 --right-model "Sonos One" \
  --line-in --repeat 2 --log-file bond.log --state-file zone.xml
```

### What success looks like

- HTTP **200** on `AddHTSatellite`
- Zone state shows `HTSatChanMapSet` with Five as `LF,RF` and Ones as `LR` / `RR`
- Line-in selected on the Five if you passed `--line-in`

### What firmware veto looks like

- HTTP **500** with UPnP `errorCode` **401** / **800** (logged in `bond.log`)
- Means the speaker firmware refused HT primary — not a Mac install issue

## Tests

```bash
source .venv/bin/activate
python -m pytest -q
```

## Legal

Local/personal reverse-engineering for interoperability. Do **not** redistribute patched official Sonos binaries.
