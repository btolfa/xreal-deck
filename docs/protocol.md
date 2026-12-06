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

| Operation | msg_id | RPC id | one-xr / cli | GarfDev | SDK name | Status |
|---|---|---|---|---|---|---|
| get version | `0x271D` | 13 | yes | - | `NRGlassesGetSWVersion` | confirmed |
| get id | `0x2729` | 25 | yes | - | `NRGlassesGetID` | confirmed |
| set brightness 0-9 | `0x271C` | 12 | yes | - | `NRDisplaySetBrightnessLevel` | confirmed |
| set dimmer 0 clear, 1 shade, 2 theatre | `0x2727` | 23 | yes | - | `NREcSetLevel` | confirmed |
| set spatial mode | `0x282C` | 284 | - | yes | `NRGlassesSetSpaceMode` | confirmed (values only from GarfDev) |
| get spatial mode | `0x28B5` | 421 | - | yes | outside the SDK table | **unconfirmed** |
| get stabilizer | `0x28A6` | 406 | - | yes | outside the SDK table | **unconfirmed** |
| set stabilizer | `0x28A7` | 407 | - | yes | outside the SDK table | **unconfirmed** |

Spatial mode values (GarfDev): 0 Anchor, 1 Follow, 2 Side View, 3 UltraWide.

The unconfirmed ids stay in the allow-list only until the Mac spike (openspec tasks 2.4, 2.5): an id that does not
behave as described there is removed. The stabilizer get/set direction is settled by sending GET to both ids.

## Candidates, not in the allow-list

| Operation | msg_id | Evidence |
|---|---|---|
| get brightness | `0x271B` | SDK `NRDisplayGetBrightnessLevel` only |
| get dimmer | `0x2726` | SDK `NREcGetLevel` only |

Task 2.7 decides whether they join the allow-list after a read-only GET on the glasses.

## Spike results

Not run yet: the glasses have not been connected to the Mac.
