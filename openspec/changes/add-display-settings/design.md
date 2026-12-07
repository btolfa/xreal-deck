# Design

## Context

See proposal.md for motivation. The plugin from `add-xreal-companion-plugin` exists: `py_modules/xreal_one.py`
(an `Op` allow-list enum and typed getters/setters, no raw send), `main.py` (`get_state`, one `set_*` per setting via
`_set`, profiles with `SETTINGS` as the apply order), `src/index.tsx` (`SliderField` with notch labels for brightness,
dimmer and spatial mode, `ToggleField` for the stabilizer), and the allow-list with evidence in `docs/protocol.md`.

What shapes this change:

- Wire msg_id = 10000 + RPC id. The SDK table in kevindurb/xreal-linux lists wire ids in decimal (10003-10297), so
  "RPC 10271" in earlier notes is wire id 10271 = `0x281F`, RPC id 271.
- The first spike's lesson: a GET body (`18 00`) sent to a setter id acts as a set to 0 (`0x28A7`). A GET goes only
  to ids a source names as a getter.
- Spatial mode UltraWide was never tried: the fixture `tests/fixtures/one_pro_fw_1.9.1.json` holds only
  `0x282C` = 1, and `docs/protocol.md` matched only values 0 and 1. GarfDev's app never sends `0x282C` = 3: it enters
  UltraWide with `0x2826` = 1, and leaves it with `0x2826` = 0 followed by `0x282C`. (The spike settled it
  differently; see "UltraWide" below.)
- kevindurb/xreal-linux `docs/findings.md`: the glasses' EDID follows the aspect-ratio mode (UltraWide shows up as a
  3840x1080 monitor), so format and UltraWide changes are a display hot-plug for the host.

### Candidate ids, re-checked against the sources (2026-12-06)

| Setting | Get | Set | SDK (kevindurb) | GarfDev | one-xr / cli | Verdict |
|---|---|---|---|---|---|---|
| colour temp level count | `0x281E` | - | `NRDisplayGetColorTemperatureLevelCount` `{}` → `{1,2}` | "9 levels, 4000-10000 K", no id | - | agrees; ids from SDK only |
| colour temp level | `0x281F` | `0x2820` | `NRDisplayGet/SetColorTemperatureLevel`, set `{1: varint}` | no id | - | agrees; ids from SDK only |
| UltraWide enable | `0x2825` | `0x2826` | `NRGlassesGet/SetUltraWideEnable` | RE table + app (live get, set) | - | two sources agree |
| aspect-ratio count | `0x2868` | - | outside the SDK table | app `getAspectRatioCount` | - | GarfDev only |
| aspect ratio | `0x286A` | `0x286B` | outside the SDK table | RE table; app reads `0x286A` live, never calls the setter | - | GarfDev only; slot → format mapping unknown ("nine slots") |
| native recenter | - | `0x2827` | `NRGlassesRecenter`, request `{}` | RE table; app sends body `1a 00` | - | two sources agree; body `1a 00`, not `18 00` |
| spatial recenter | - | `0x28B6` | outside the SDK table | RE table only, no body | - | dropped: one source, unknown body |
| wear detection | `0x2718` | `0x2719` | `NRProximityIsEnable` / `NRProximitySetEnable` | app `getWear` / `setWear`, live | - | two sources agree; kevindurb read it (= 1) on a 1S |
| sleep timer (handoff note) | `0x2886` | `0x2887` | not in the table (10374/10375 is past its range) | not found | - | **disagreement: no source names these ids**; not used |
| sleep timer level | `0x2805` count, `0x2806` | `0x2807` | `NRPowerSaveGetSleepTimeLevelCount` / `GetSleepTimeLevel` / `SetSleepTimeLevel` | "30 s-60 min / never", no id | - | ids from SDK only; replaces `0x2886`/`0x2887` |
| sleep time (raw) | `0x2715` | `0x2716` | `NRPowerSaveGet/SetSleepTime` | - | - | not used: unit unknown, levels are enough |
| colour calibration type | `0x275B` | `0x275C` | `NRDisplayGet/SetColorCalibrationType` | "low-medium risk", no id | - | ids agree; values unknown → Non-Goal |
| colour temp (raw) | `0x2755` | `0x2756` | `NRDisplayGet/SetColorTemperature`, 3-field request | - | - | not used: the level API is the one the menu offers |
| curved UltraWide | - | - | none | listed as host-side rendering ("warp an UltraWide framebuffer") | - | no glasses command → Non-Goal |

one-xr and xreal-one-cli name none of the new ids; their tables stop at the first change's commands.

## Goals / Non-Goals

**Goals:**

- Each new command enters `docs/protocol.md` only after it worked on the user's One Pro in the Mac spike.
- Every new setting is read back from the glasses, like the existing ones; the backend keeps no setting state.

**Non-Goals:**

- Curved UltraWide: no glasses command; it would mean rendering on the Deck, which XRGaming's Breezy already does.
- Colour calibration (`0x275B`/`0x275C`): it selects a calibration type with unknown values, next to calibration
  data this project must never touch. Revisit only if a source documents the values.
- Spatial recenter `0x28B6`, the raw sleep-time and raw colour-temperature APIs, and the level-count getters at run
  time (the spike reads the counts once; the plugin uses the constants).
- Wear detection and sleep timer in profiles: they are device preferences, not per-scene settings.

## Decisions

### Spike first, one command at a time, the user watching

Same shape as the first change: extend `Op` and the CLI, then run on the Mac with the glasses attached. Getters
first, using only the getter ids in the table above. Then each setter: read, set to another value, see the effect,
read back, set back, read back. A setter that answers non-zero, has no visible effect, or does anything else is
removed from `Op` and the spec delta before any plugin code uses it. Frames go to a new fixture
`tests/fixtures/one_pro_display_settings.json` (device id redacted, like the first).

### Value mappings come from the glasses' own menu

The level → kelvin, aspect slot → format, and sleep level → duration mappings are not in the sources. During the
spike the user changes each setting in the glasses' own menu and we read the getter after each change. The plugin
sends only values seen this way, so it cannot select a slot the menu never offers (GarfDev: "validate each EDID").
If a mapping cannot be learned this way, the setting is dropped.

- Alternative: try setter values 0..count-1 and watch. Rejected: aspect slots include formats not valid on this
  hardware, and a bad EDID can drop the video link.

### UltraWide: its own control, on top of Anchor

UltraWide is a screen mode on top of Anchor, not a fourth spatial mode. The spike (tasks 2.4-2.5,
`docs/protocol.md`) and the Deck walkthrough (5.1) settled how it works:

- `0x282C` = 3 does not enter UltraWide (status 0, the glasses go to Anchor), so spatial mode offers only Anchor,
  Follow and Side View.
- `0x2825` says whether UltraWide is on, and `0x28B5` reads Anchor while it is. The glasses' menu offers no Follow
  and no Side View in UltraWide.
- `0x286B` outside UltraWide enters UltraWide in that format, and switches the format inside it. `0x2826` = 1 inside
  UltraWide resets the format, so it is never sent. `0x2826` = 0 turns UltraWide off and leaves the glasses in
  Anchor.

So the panel has an "UltraWide" control with Off, 21:9 (slot 3), 16:18 (slot 7) and 32:9 (slot 2), enabled in Anchor
like the glasses' menu, and the state has an `ultrawide` key with one of those values (`0x286A` is read only when
`0x2825` = 1; outside UltraWide it reads 1, which is not a format). Selecting Follow or Side View while UltraWide is
on sends `0x2826` = 0, then `0x282C`; selecting Anchor then sends nothing.

Alternative considered:

- Alternative: UltraWide as a fourth spatial mode (this change's first design). Rejected on the Deck: the panel
  showed "UltraWide" where the glasses show Anchor + UltraWide, and choosing Anchor turned UltraWide off.

### Busy after a display change: resend on 5001

After `0x2826`, `0x282C` or `0x286B` the glasses reject the next of these with status 5001 for about 3 s (3.25 s
and 3.41 s measured). These three setters are resent on 5001 every 0.25 s until 8 s have passed, in
`xreal_one.py`; every other status, and 5001 on any other id, fails at once as before. The user chose this scope.

- Alternative: a fixed pause after each display change. Rejected: the busy time is measured, not documented, and a
  short pause shows 5001 to the user.
- Alternative: retry every setter on 5001. Rejected: 5001 was seen only after display changes.

### One set at a time

On the Deck, colour temperature 5, 4, 3, 2 sent without waiting for answers read back 3, while the panel showed 2:
a dragged slider sends a set per notch. `main.py` `_set` holds an `asyncio.Lock`, so sets go one at a time in call
order. The user chose this over sending only the last value from the panel. `get_state` takes the same lock: closing
a dropdown remounts the panel, and the new panel's read ran mid-change (UltraWide off, Follow not yet sent) and
showed Anchor.

### Recenter: an empty-message request

`0x2827` is an action. The module gets `recenter()` sending body `1a 00` (field 3, empty message), as GarfDev does
and as the SDK's `{}` request implies. It is not a GET (`18 00`): after `0x28A7` we do not guess what `18 00` does to
an action id. The panel shows a "Recenter" `ButtonItem` under spatial mode.

### UI controls

- Colour temperature: `SliderField` 0-8, notch labels only at the ends with the kelvin values the spike confirms
  (or "Warm" / "Cool" if the direction is all we learn), value shown as the level.
- UltraWide: `DropdownItem` (Off, 21:9, 16:18, 32:9), enabled in Anchor. Not a slider: each step re-plugs the
  display and blinks, so a choice is applied once, when picked (user, Deck walkthrough).
- Wear detection: `ToggleField`.
- Sleep timer: `SliderField` with one notch per level, labelled with durations.
- Recenter: `ButtonItem`.

All disabled when not connected, errors inline, as today.

### Profiles gain colour temperature and UltraWide

`SETTINGS` becomes `dimmer, brightness, colour_temp, stabilizer, spatial_mode, ultrawide`: UltraWide goes after
spatial mode, because Follow and Side View turn it off. `_valid` accepts the new keys, so old `profiles.json`
files stay valid (all keys optional), and rejects an UltraWide format together with a spatial mode other than
Anchor. Save current always includes `ultrawide`, "off" when it is off. Built-in profiles do not change. Wear
detection and sleep stay out (Non-Goals).

### Readback in `get_state`

`get_state` reads the new getters after the existing four; `0x286A` only when `0x2825` = 1.
A getter that the spike dropped is simply not
read; the state has no key for it and the panel hides that control.

## Risks / Trade-offs

- [Colour temp and sleep ids come from one source (SDK, a different host library) and aspect ratio from one
  (GarfDev, a One on 1.9.0)] → the spike is the second line of evidence; `docs/protocol.md` records each id with its
  sources and the spike result.
- [A format or UltraWide change re-plugs the display on the Deck; gamescope may switch resolution or blank] →
  the Mac spike notes what macOS does; the Deck walkthrough checks Game Mode; the README warns if it needs a
  restart of the game.
- [`0x282C` = 3 was wrong: it selects Anchor] → settled by the spike; UltraWide goes through `0x286B` (on, format) and
  `0x2826` = 0 (off).
- [A spatial mode "ultrawide" in a hand-edited `profiles.json` is now invalid] → save current never wrote it
  (`0x28B5` never reads 3), so only hand-edited files are affected; the panel reports the file as unexpected.
- [The busy time after a display change is measured on one firmware] → the 8 s deadline is more than twice the
  measured 3.4 s; a longer busy time shows as a rejection with status 5001.
- [Wear detection off may keep the display on when not worn, so the glasses keep drawing power from the Deck] → the
  toggle shows the glasses' state; the default stays the glasses' own.
- [Recenter in Follow does nothing visible: the screen already stays centred (spike 2.6)] → the spec scenario
  covers Anchor only.
- [XRGaming's Breezy draws its own virtual screen; native recenter and UltraWide do not affect it] → README says
  these controls are for native modes.

## Migration Plan

Archive `add-xreal-companion-plugin` first: this change's deltas modify its `glasses-control` and `profiles`
specs. Existing `profiles.json` files load unchanged. Rollback: reinstall the previous ZIP; profiles with the new
keys make the old version reject the whole `profiles.json` ("unexpected format"), so after a rollback the user
deletes that file or reinstalls this version.
