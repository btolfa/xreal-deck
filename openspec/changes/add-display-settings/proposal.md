# Proposal

## Why

The QAM panel covers brightness, dimmer, spatial mode and the stabilizer. Andromeda on macOS also offers colour
temperature, an UltraWide format selector, wear detection and a recenter hotkey; on the Deck these are still only
reachable through the glasses' button menu, and recentering mid-game means fumbling for the glasses' buttons. The
sources (`docs/handoff.md`) now name msg_ids for all of them, so they can be verified the same way the first change
verified its commands.

## What Changes

- A second Mac spike verifies the new commands on the user's One Pro before any of them enters the allow-list in
  `docs/protocol.md`: getters first, then each setter set and set back with the user watching. A command that
  misbehaves is dropped, and the panel ships without it.
- New panel controls, each only if its commands pass the spike:
  - colour temperature: a 9-notch slider (levels 0-8, 4000-10000 K per GarfDev);
  - UltraWide format: a slider with notches 21:9, 16:18, 32:9, used while spatial mode is UltraWide;
  - recenter: a button that recenters the virtual screen, replacing a hotkey;
  - wear detection: a toggle (proximity sensor on/off);
  - sleep timer: a slider over the glasses' sleep levels (lowest priority; dropped if the spike cannot map levels to
    durations).
- The panel reads every new setting back from the glasses, like the existing ones.
- Profiles may hold colour temperature and UltraWide format. Existing saved profiles stay valid.
- The spike also checks how spatial mode UltraWide is entered: the plugin sends `0x282C` = 3, which was never tried
  on the glasses, while GarfDev enters it with the UltraWide enable setter `0x2826`.

Out of scope (Non-Goals in design.md): curved UltraWide (no glasses command; GarfDev lists it as host-side
rendering), colour calibration (`0x275B`/`0x275C` select a calibration type whose values are unknown), spatial
recenter `0x28B6` (one source, no request body known), wear and sleep in profiles, brightness enhancement, text
optimisation, button remapping, custom presets, screen distance / size / translation.

## Capabilities

### New Capabilities

<!-- none -->

### Modified Capabilities

- `glasses-control`: new settings (colour temperature, UltraWide format, wear detection, sleep timer) with readback,
  and a recenter action. The capability is introduced by `add-xreal-companion-plugin`, which must be archived first.
- `profiles`: profiles may hold colour temperature and UltraWide format; the apply order gains both.

## Impact

- `docs/protocol.md`: new allow-list rows with sources and spike results; `tests/fixtures/`: a new fixture with the
  spike frames.
- `py_modules/xreal_one.py`: new `Op` entries and typed getters/setters, an empty-body request for recenter.
- `main.py`: `get_state` reads the new settings; new setters and `recenter`; profile validation and apply order.
- `src/index.tsx`: new sliders, toggle and button.
- `README.md`: the new controls and the firmware they were tested on.
- Deck: UltraWide format and spatial mode UltraWide change the glasses' EDID, so the Deck sees a display change;
  the Deck walkthrough checks how Game Mode reacts.
