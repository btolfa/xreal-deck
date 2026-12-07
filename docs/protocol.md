# XREAL One control protocol (port 52999)

Unofficial, reverse-engineered. This file is the plugin's allow-list and its evidence. The plugin sends nothing that is
not in the allow-list below, and never anything that updates or flashes firmware, MCU or DSP.

## Sources

| Key | Source | What it is |
|---|---|---|
| one-xr | [Skarian/one-xr](https://github.com/Skarian/one-xr) `XrControlProtocol.kt`, `XrControlSession.kt`, `XrControlCommandParityTest.kt` | Kotlin library for One / One Pro, constants cross-checked against xr-tools |
| cli | [georgehorrell/xreal-one-cli](https://github.com/georgehorrell/xreal-one-cli) `xreal` | Python CLI, verified on One Pro fw 1.8.1; its docstring credits one-xr and xr-tools, so it is not independent of one-xr |
| GarfDev | [GarfDev/xreal-one-control-panel](https://github.com/GarfDev/xreal-one-control-panel) `docs/REVERSE_ENGINEERING.md` | RPC ids recovered from One firmware 1.9.0, read-only queries on a One |
| SDK | [kevindurb/xreal-linux](https://github.com/kevindurb/xreal-linux) `docs/xreal-link-messages.md` section 2 | Request ids 10003-10297 recovered from the host SDK `libnr_service.so` (ControlGlasses 3.1.0); tested on a 1S |

Independent lines of evidence: one-xr (+ cli), GarfDev, SDK.

## Wire format

`msg_id (u16 BE) | length (u32 BE, bytes after this field) | txid (u32 BE) | body`. Requests set the txid top bit;
responses echo the txid with the bit clear and carry the request's msg_id. Frames the glasses send on their own (key
state `0x272E`, temperature and other notifications) have no txid. Wire msg_id = 10000 + RPC id.

Body (protobuf wire format):

- GET request: `18 00`; integer SET request: `1a <len> 08 <varint>`.
- Response: `22 <len> <nested>`. In the nested message field 1 (`08`) is the status, field 2 the value (`10` varint,
  `12` string). The SDK's response layouts (`{ 1: varint, 2: ... }`) explain this: proto3 does not serialise zero
  values, so status 0 and a value of 0 are absent (`22 00` is a successful SET, and a GET answering 0).
- A non-zero status (for example 10001) is a rejection.

## Allow-list

Every id below was sent from a Mac to an XREAL One Pro on firmware 1.9.1.20260820191100 (openspec tasks 2.4-2.6
of `add-xreal-companion-plugin`, 2.1-2.7 of `add-display-settings`).
Each setter was set and set back, with its effect seen in the glasses and the value read back with its getter.

| Operation | msg_id | RPC id | one-xr / cli | GarfDev | SDK name | One Pro 1.9.1 |
|---|---|---|---|---|---|---|
| get version | `0x271D` | 13 | yes | - | `NRGlassesGetSWVersion` | verified |
| get id | `0x2729` | 25 | yes | - | `NRGlassesGetID` | verified |
| get brightness 0-9 | `0x271B` | 11 | - | - | `NRDisplayGetBrightnessLevel` | verified |
| set brightness 0-9 | `0x271C` | 12 | yes | - | `NRDisplaySetBrightnessLevel` | verified |
| get dimmer | `0x2726` | 22 | - | - | `NREcGetLevel` | verified |
| set dimmer 0 clear, 1 shade, 2 theatre | `0x2727` | 23 | yes | - | `NREcSetLevel` | verified |
| set spatial mode | `0x282C` | 284 | - | yes | `NRGlassesSetSpaceMode` | verified |
| get spatial mode | `0x28B5` | 421 | - | yes | outside the SDK table | verified |
| get stabilizer | `0x28A6` | 406 | - | yes | outside the SDK table | verified |
| set stabilizer | `0x28A7` | 407 | - | yes | outside the SDK table | verified |
| get colour temp level count (CLI only) | `0x281E` | 270 | - | - | `NRDisplayGetColorTemperatureLevelCount` | verified, 9 |
| get colour temp level | `0x281F` | 271 | - | - | `NRDisplayGetColorTemperatureLevel` | verified |
| set colour temp level 0 warmest - 8 coolest | `0x2820` | 272 | - | - | `NRDisplaySetColorTemperatureLevel` | verified |
| get UltraWide enable | `0x2825` | 277 | - | yes | `NRGlassesGetUltraWideEnable` | verified |
| set UltraWide enable | `0x2826` | 278 | - | yes | `NRGlassesSetUltraWideEnable` | verified |
| recenter, body `1a 00` | `0x2827` | 279 | - | yes | `NRGlassesRecenter` | verified in Anchor |
| get aspect-ratio slot count (CLI only) | `0x2868` | 344 | - | yes | outside the SDK table | verified, 9 |
| get aspect-ratio slot | `0x286A` | 346 | - | yes | outside the SDK table | verified |
| set aspect-ratio slot 3 21:9, 7 16:18, 2 32:9 | `0x286B` | 347 | - | yes | outside the SDK table | verified |
| get wear detection | `0x2718` | 8 | - | yes | `NRProximityIsEnable` | verified |
| set wear detection | `0x2719` | 9 | - | yes | `NRProximitySetEnable` | verified |
| get sleep level count (CLI only) | `0x2805` | 245 | - | - | `NRPowerSaveGetSleepTimeLevelCount` | verified, 6 |
| get sleep level | `0x2806` | 246 | - | - | `NRPowerSaveGetSleepTimeLevel` | verified |
| set sleep level 0 30 s, 1 5 min, 2 10 min, 3 20 min, 4 1 h, 5 never | `0x2807` | 247 | - | - | `NRPowerSaveSetSleepTimeLevel` | verified |

Spatial mode values (GarfDev, matched on the glasses for 0 and 1): 0 Anchor, 1 Follow, 2 Side View. Value 3 is
never sent: it selects Anchor, not UltraWide; UltraWide is `0x2826` (see the display settings spike).

## Spike results (One Pro, firmware 1.9.1.20260820191100)

Raw frames: [tests/fixtures/one_pro_fw_1.9.1.json](../tests/fixtures/one_pro_fw_1.9.1.json) (device id redacted).

- All getters answer status 0 with the value in field 2; a value of 0 comes back as `22 00`.
- **A GET body sent to a setter id is a SET.** `18 00` to `0x28A7` answered `22 00` and turned the stabilizer off:
  the glasses read the missing value as 0. Never probe a setter id with GET to learn its direction.
- Setting the stabilizer switches spatial mode to Follow (seen on the Deck). The panel re-reads state after it, and
  profiles set spatial mode after the stabilizer.
- Brightness and dimmer have working getters (`0x271B`, `0x2726`): after each set, the getter returns the value just
  set. The plugin reads them instead of remembering the last value set.
- Two clients: two connections to 52999 at once both get answers, and closing one leaves the other working. The
  plugin may keep its connection open while other tools (XRGaming) use the glasses.
- Unsolicited frames seen without a txid: `0x273D` (`18 02`, then `18 01`) and `0x278A` (`1a 07 08 <n> 15 <f32>`,
  values about 42.8 and 32.6, likely temperatures). The client logs and drops them.

## Display settings spike (One Pro, firmware 1.9.1.20260820191100)

Openspec change `add-display-settings`. Raw frames:
[tests/fixtures/one_pro_display_settings.json](../tests/fixtures/one_pro_display_settings.json).

Getters (task 2.1): `0x281E`, `0x281F`, `0x2825`, `0x2868`, `0x286A`, `0x2718`, `0x2805`, `0x2806` all answer
status 0 with the value in field 2. Counts: 9 colour temperature levels, 9 aspect-ratio slots, 6 sleep levels.

Value mappings, read with the getters while the user changed each setting in the glasses' own menu (task 2.2):

- Colour temperature `0x281F`: 0 warmest to 8 coolest, one step per menu notch. The menu shows colours, no kelvin
  values, so the kelvin range is not confirmed.
- Aspect ratio `0x286A`: in UltraWide, slot 3 = 21:9, slot 7 = 16:18, slot 2 = 32:9; outside UltraWide it reads 1.
  Entering UltraWide from the menu opened 21:9. macOS changes the display resolution on every format change (display
  hot-plug).
- UltraWide from the menu: `0x2825` reads 1 and spatial mode `0x28B5` reads 0 (Anchor), not 3. Leaving it sets
  `0x2825` back to 0 and restores the previous spatial mode.
- Sleep level `0x2806`: 0 = 30 s, 1 = 5 min, 2 = 10 min, 3 = 20 min, 4 = 1 h, 5 = never.
- Colour temperature setter `0x2820` (task 2.3): 8 → 4 answered status 0, read back 4, and the picture turned visibly
  warmer; set back to 5, read back 5.
- Spatial mode UltraWide (task 2.4): `0x282C` = 3 answers status 0 but does not enter UltraWide: the glasses go to
  Anchor (`0x28B5` = 0, `0x2825` = 0). GarfDev's `0x2826` = 1 enters UltraWide (status 0, `0x2825` = 1,
  `0x28B5` = 0) in the format last chosen. `0x2826` = 0 leaves it (status 0) into Anchor. A `0x282C` = 1 sent
  right after that was rejected with **status 5001**; the same request about 30 s later answered status 0 and read back
  Follow. GarfDev sends the two without a pause (`main.js`).
- UltraWide format setter `0x286B` (task 2.5, in UltraWide): slots 3, 7, 2 each answered status 0, read back the slot
  sent, and showed 21:9, 16:18, 32:9; macOS changed the display resolution each time.
- **Status 5001 = busy.** After a display change (`0x2826`, `0x282C`, `0x286B`) the glasses reject the next display
  setter with status 5001 for about 3 s. Leaving UltraWide then `0x282C` = Follow went through after 3.25 s
  (11 tries, 0.25 s apart) and 3.41 s. The module resends these three setters on 5001 for up to 8 s; every other
  setter fails on the first non-zero status.
- **`0x286B` outside UltraWide enters UltraWide** in that format: from Anchor slot 7 showed UltraWide 16:18, from
  Follow slot 3 read back `0x2825` = 1, slot 3, `0x28B5` = 0. A format is not kept for a later entry.
- **`0x2826` = 1 while already in UltraWide** switched slot 7 to slot 2 (32:9, the format the earlier entries used).
- Recenter `0x2827`, body `1a 00` (task 2.6): status 0 in Anchor and in Follow. In Anchor, with the head turned
  away, the screen moved to where the user was looking. In Follow nothing visible: the screen already stays centred.
- Wear detection `0x2719` (task 2.7): 0 and 1 answered status 0 and read back. The glasses' menu has no such item, so
  the effect was checked instead: with 0, glasses taken off kept the display on; with 1, putting them on and taking
  them off turned it off. Switching it on while the glasses lie unworn does not turn the display off.
- Sleep level `0x2807` (task 2.7): 2 → 3 answered status 0, read back 3, and the menu showed 20 min; set back to 2.
- Unsolicited `0x2712` (64-byte body, no txid) arrived when the glasses were put on; dropped like the others.
- **UltraWide is a screen mode on top of Anchor** (Deck, task 5.1): from the glasses' menu, `0x2825` = 1 with
  `0x28B5` = 0 (Anchor); the menu offers no Follow and no Side View in UltraWide. The plugin turns UltraWide on and
  switches its format with `0x286B` alone, and off with `0x2826` = 0; it never sends `0x2826` = 1.
- **Concurrent sets end on a wrong value** (Deck, task 5.1): colour temperature 5, 4, 3, 2 sent on one connection
  without waiting for answers read back 3; sent one after another, the last value sticks. A dragged slider does
  this, so the plugin sends one set at a time, in call order.
