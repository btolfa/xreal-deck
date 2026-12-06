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

Every id below was sent from a Mac to an XREAL One Pro on firmware 1.9.1.20260820191100 (openspec tasks 2.4-2.6).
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

Spatial mode values (GarfDev, matched on the glasses for 0 and 1): 0 Anchor, 1 Follow, 2 Side View, 3 UltraWide.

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
