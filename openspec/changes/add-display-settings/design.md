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
  UltraWide with `0x2826` = 1, and leaves it with `0x2826` = 0 followed by `0x282C`.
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

### UltraWide: spatial mode stays the switch, a separate format slider

The spatial mode slider keeps its UltraWide notch as the only way in and out of UltraWide. A new slider "UltraWide
format" (21:9, 16:18, 32:9) sets the aspect ratio and is enabled whenever connected; the format applies when
UltraWide is active.

How the UltraWide notch is sent is decided by the spike: if `0x282C` = 3 enters UltraWide and `0x28B5` reads 3
back, nothing changes; otherwise `set_spatial_mode` follows GarfDev (enter with `0x2826` = 1; leave with
`0x2826` = 0, then `0x282C`). Either way the spec and the panel stay the same. The spike also checks that a format
set outside UltraWide is used on the next entry (spec scenario "Format chosen outside UltraWide"); if not, the
format slider is enabled only in UltraWide and the scenario is changed.

- Alternative: Andromeda's single "Off / 21:9 / 16:18 / 32:9" control. Rejected: it would duplicate the spatial
  mode's UltraWide notch, so two controls would own one glasses state.

### Recenter: an empty-message request

`0x2827` is an action. The module gets `recenter()` sending body `1a 00` (field 3, empty message), as GarfDev does
and as the SDK's `{}` request implies. It is not a GET (`18 00`): after `0x28A7` we do not guess what `18 00` does to
an action id. The panel shows a "Recenter" `ButtonItem` under spatial mode.

### UI controls

- Colour temperature: `SliderField` 0-8, notch labels only at the ends with the kelvin values the spike confirms
  (or "Warm" / "Cool" if the direction is all we learn), value shown as the level.
- UltraWide format: `SliderField` with three notches.
- Wear detection: `ToggleField`.
- Sleep timer: `SliderField` with one notch per level, labelled with durations.
- Recenter: `ButtonItem`.

All disabled when not connected, errors inline, as today.

### Profiles gain colour temperature and UltraWide format

`SETTINGS` becomes `dimmer, brightness, colour_temp, stabilizer, ultrawide_format, spatial_mode`: format before
spatial mode so a profile enters UltraWide in its own format. `_valid` accepts the new keys, so old
`profiles.json` files stay valid (all keys optional). Built-in profiles do not change. Wear detection and sleep stay
out (Non-Goals).

### Readback in `get_state`

`get_state` reads the four new getters after the existing four. A getter that the spike dropped is simply not
read; the state has no key for it and the panel hides that control.

## Risks / Trade-offs

- [Colour temp and sleep ids come from one source (SDK, a different host library) and aspect ratio from one
  (GarfDev, a One on 1.9.0)] → the spike is the second line of evidence; `docs/protocol.md` records each id with its
  sources and the spike result.
- [A format or UltraWide change re-plugs the display on the Deck; gamescope may switch resolution or blank] →
  the Mac spike notes what macOS does; the Deck walkthrough checks Game Mode; the README warns if it needs a
  restart of the game.
- [`0x282C` = 3 may be wrong or do something else] → tried in the spike with the user watching, with
  `0x282C` = 0 as the way back; fall back to GarfDev's sequence is a decision recorded above, not a runtime branch.
- [Wear detection off may keep the display on when not worn, so the glasses keep drawing power from the Deck] → the
  toggle shows the glasses' state; the default stays the glasses' own.
- [Recenter in Follow mode may do nothing visible] → the spike tries it in Anchor and Follow; the spec scenario
  covers Anchor only.
- [XRGaming's Breezy draws its own virtual screen; native recenter and UltraWide do not affect it] → README says
  these controls are for native modes.

## Migration Plan

Archive `add-xreal-companion-plugin` first: this change's deltas modify its `glasses-control` and `profiles`
specs. Existing `profiles.json` files load unchanged. Rollback: reinstall the previous ZIP; profiles with the new
keys make the old version reject the whole `profiles.json` ("unexpected format"), so after a rollback the user
deletes that file or reinstalls this version.
