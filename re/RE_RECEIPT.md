# RE Receipt — Sonos Desktop Controller HT / surround eligibility

## Binary artifact (version pinned)

| Field | Value |
| --- | --- |
| Product | Sonos Desktop Controller (S2) |
| Package | `Sonos.Controller` winget / installer `Sonos_90.0-77070.exe` |
| ProductVersion (Setup.ini) | **90.0.77070** |
| PackageName | `Sonos.msi` |
| ProductCode | `{6FB7DAEC-5DAD-491E-9951-4684423F291C}` |
| Desktop UI assembly | `Sonos.Controller.Desktop.dll` FileVersion **90.0.70.70**, ProductVersion **17.2.3** |
| Control library | `sclib-csharp.dll` (37,153,792 bytes) — native + SWIG core |
| Launcher | `Sonos.exe` FileVersion 6,0,0,34230 |
| Obtain path | `https://update-software.sonos.com/software/rT0797IawE/Sonos_90.0-77070.exe` |

RE tooling: Python string/needle scanners, ISx v0.3.11, portable 7za, `msiexec /a`.

## Stock check that blocks Five-as-primary

### Client-side HT primary candidate enumeration

`sclib-csharp.dll` RTTI / class names:

- `RHTPrimaryZPCandidateEnumerator` — zone players allowed as HT primary (“soundbar”)
- `RSurroundZPCandidateEnumerator` — speakers allowed as surround satellites
- Wizard pages: `SCBondingMemberSelectSurroundPrimaryPage`, `SCBondingBondingSurroundsPage`, `SCBondingWizard`

Product catalog strings include **Five** and **One** *and* HT products (Playbar, Playbase, Beam, Arc, Arc Ultra, Ray, Amp). Five is in the catalog but **not** offered as HT primary by the candidate enumerator the bonding wizard uses.

### Bonding eligibility strings (client gates)

| Offset (approx) | String |
| --- | --- |
| 25982727 | `Atmos capable surround cannot be bonded to non-Atmos HT primary.` |
| 25982787 | `%s can't be bonded to legacy HT primaries.` |
| 26026906 | `product is null and failed to add front satellite candidates` |
| 26522967 | `failed to get HH while looking for HT primary candidates` |
| 265345xx | `new channel map is not valid.` / `creating bonding op for %s` |

### Protocol the stock app issues after the gate

| Symbol | Role |
| --- | --- |
| `AddHTSatellite` | SOAP action |
| `RemoveHTSatellite` | remove satellite |
| `ChannelMapSet` | stereo/bonded-zone arg name in binary; **not** the HT satellite arg |
| `HTSatChanMapSet` | **live SCPD** `AddHTSatellite` in-argument + ZGT topology attribute |
| `SatRoomUUID` | remove-by-UUID |
| `LF,RF` | primary front L/R tokens |
| `urn:schemas-upnp-org:service:DeviceProperties:1` | service |

Live SCPD excerpt (`http://<player>:1400/xml/DeviceProperties1.xml`):

```xml
<action>
  <name>AddHTSatellite</name>
  <argumentList>
    <argument>
      <name>HTSatChanMapSet</name>
      <direction>in</direction>
      <relatedStateVariable>HTSatChanMapSet</relatedStateVariable>
    </argument>
  </argumentList>
</action>
```

Wrong arg name (`ChannelMapSet`) → UPnP **402 Invalid Args** (verified on Arc).

Stereo music uses **`AddBondedZones`** — different from HT `AddHTSatellite`.

### Live ChannelMapSet shape (LAN corroboration)

```text
HTSatChanMapSet="RINCON_<primary>:LF,RF;RINCON_<left>:LR;RINCON_<right>:RR[;RINCON_<sub>:SW]"
```

## Jury-rig mechanism

This project **skips** `RHTPrimaryZPCandidateEnumerator` / wizard gates and emits the same `DeviceProperties.AddHTSatellite` `HTSatChanMapSet` the app would after a successful gate, targeting **Five as LF,RF primary** and **two Ones as LR/RR**. Firmware rejections are captured fail-loud.

## Firmware-class veto (live)

Model table in `sclib-csharp.dll`: Five = **S24** (music), Arc = **S19** HT, Beam = S14 HT.

Live `/info` capabilities:

- Arc: `HT_PLAYBACK`, `HT_POWER_STATE`, `HT_SOURCE`, HDMI → AddHTSatellite **accepted** by stack.
- Sub Mini: no `HT_PLAYBACK` → AddHTSatellite returns durable **UPnP 401** (Invalid Action) twice via shipped CLI.

Conclusion: device firmware enforces HT primary capability beyond the app gate. A Five is expected to match the non-`HT_PLAYBACK` class (confirm when online).
