# Tasks

## 1. Protocol module: candidate ops

- [x] 1.1 Add the candidate ids from design.md's table (getters `0x281E`, `0x281F`, `0x2825`, `0x2868`, `0x286A`, `0x2718`, `0x2805`, `0x2806`; setters `0x2820`, `0x2826`, `0x286B`, `0x2719`, `0x2807`; recenter `0x2827`) to `Op` in `py_modules/xreal_one.py` with typed getters/setters, and `recenter()` sending body `1a 00`; verify a unit test in `tests/test_xreal_one.py` checks the recenter frame bytes and that no getter method uses a setter id
- [x] 1.2 Expose the new ops in the `python -m xreal_one` CLI; verify `--help` lists them and still no raw-send command, and `mise run check` passes

## 2. Mac spike (glasses on the Mac, the user watching)

- [x] 2.1 Read-only: send each new getter once and record the answers (colour temp level and count, UltraWide enable, aspect-ratio count and slot, wear detection, sleep level and count); verify every answer has status 0 and save the frames to `tests/fixtures/one_pro_display_settings.json` with the device id redacted
- [x] 2.2 Mappings: the user changes colour temperature, UltraWide format (in UltraWide) and sleep timer in the glasses' own menu, and we read the getter after each change; verify the level → kelvin direction, the slot for each of 21:9 / 16:18 / 32:9 and the level → duration table are written into `docs/protocol.md`, or the setting is marked dropped
- [x] 2.3 Colour temperature setter: set another level, watch, read back, set back; verify status 0, a visible change and matching readbacks, or drop it
- [x] 2.4 Spatial mode UltraWide: send `0x282C` = 3, read `0x28B5` and `0x2825`, then `0x282C` = 0; if it does not enter UltraWide, try GarfDev's `0x2826` = 1 / `0x2826` = 0 + `0x282C` = 0; verify which sequence works is recorded in `docs/protocol.md` (decides `set_spatial_mode`, design "UltraWide")
- [x] 2.5 UltraWide format setter: in UltraWide, set each observed slot with `0x286B` and back, noting what macOS does with the display; then set a format in Anchor and enter UltraWide; verify status 0, the visible format and readbacks, and record whether a format set outside UltraWide is kept (else change the spec scenario "Format chosen outside UltraWide" and enable the slider only in UltraWide)
- [x] 2.6 Recenter: in Anchor and in Follow, turn the head away and send `0x2827`; verify status 0 and that the screen recenters in Anchor, and record the Follow result, or drop it
- [x] 2.7 Wear detection and sleep timer setters: toggle `0x2719` off and back on, set a sleep level and back; verify status 0, the glasses' menu shows each change, and readbacks match, or drop them
- [x] 2.8 Write every passing id into the `docs/protocol.md` allow-list with its sources and the spike result; remove dropped ids from `Op`, from the CLI and their requirements from `specs/glasses-control/spec.md` (and `specs/profiles/spec.md` for colour temp / format); verify `openspec validate add-display-settings --strict` passes and `Op` matches the allow-list table
- [x] 2.9 Extend `tests/test_xreal_one.py` with the new fixture frames (parse each getter answer, encode each setter); verify `uv run python -m unittest` passes

## 3. Backend

- [x] 3.1 `get_state` reads every allow-listed new getter and maps values to names (format "21:9", sleep duration) with the spike's tables; spatial mode is UltraWide when `0x2825` = 1, and `0x286A` is read only then; verify `tests/test_main.py` against `tests/fake_glasses.py` returns the new keys and an unknown slot or level is an error, not a guess
- [x] 3.2 Add `set_colour_temp`, `set_ultrawide_format` (refused outside UltraWide), `set_wear_detection`, `set_sleep_timer` and `recenter` through `_set`; change `set_spatial_mode` to enter UltraWide with `0x2826` = 1 and leave it with `0x2826` = 0 then `0x282C` (design "UltraWide"); verify accept, reject (10001) and timeout tests for each, a test for the UltraWide enter/leave sequence, and one where 5001 is answered before status 0
- [x] 3.3 Profiles: add `colour_temp` and `ultrawide_format` to `SETTINGS` in the order dimmer, brightness, colour_temp, stabilizer, spatial_mode, ultrawide_format and to `_valid`, which refuses `ultrawide_format` without `spatial_mode` UltraWide; verify tests for apply order, save current with the new keys (format only in UltraWide), and loading a `profiles.json` written by the previous version
- [x] 3.4 UltraWide as its own setting (Deck finding, design "UltraWide"): spatial mode only Anchor / Follow / Side View from `0x28B5`; key `ultrawide` off / 21:9 / 16:18 / 32:9 set with `0x286B` and `0x2826` = 0; profiles key `ultrawide`; panel slider enabled in Anchor; sets serialised with a lock; verify tests and `mise run check` pass

## 4. QAM panel

- [x] 4.1 Add the colour temperature slider, UltraWide format slider, wear detection toggle, sleep timer slider and Recenter button to `src/index.tsx` (design "UI controls"), hiding controls whose key is absent from the state; verify `mise run check` passes
- [x] 4.2 Update `README.md` with the new controls, the tested firmware, and that recenter and UltraWide act on the glasses' native modes, not XRGaming's screen; verify the listed controls match the panel

## 5. Verify on the Deck

- [ ] 5.1 Install the ZIP from `scripts/package.sh` (user action) and walk every new and modified scenario in `specs/glasses-control/spec.md` and `specs/profiles/spec.md`; verify each passes
- [ ] 5.2 Switch UltraWide format and enter/leave UltraWide in Game Mode with a game running; verify how gamescope reacts and record it in the README (restart needed or not)

## Workflow follow-up

- Archive `add-xreal-companion-plugin` before archiving this change: these deltas modify its `glasses-control` and
  `profiles` specs (`openspec validate` reports that archive refuses MODIFIED on a missing spec until then).
