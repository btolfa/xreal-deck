# Handoff: XREAL One Pro companion app for Steam Deck

Written 2026-12-06 from research thread @thread:thr_x62vumf29w (project myspace). Read this before planning.

## Goal

A Decky Loader plugin (Quick Access Menu panel in Game Mode) that controls XREAL One Pro settings from the Steam Deck,
like [Andromeda](https://afive.dk/andromeda) does on macOS (menu-bar app, $9.99): saved profiles, brightness, lens tint
(electrochromic dimmer), colour temperature, spatial mode, UltraWide incl. a "flat" UltraWide.

## The protocol (unofficial, reverse-engineered)

The One series does not use the Air-series HID protocol. Over USB-C the glasses expose DisplayPort alt-mode video,
USB audio, HID (buttons) and two USB network interfaces (CDC NCM + CDC ECM). The glasses run DHCP;
NetworkManager on SteamOS configures them automatically (verified by kevindurb on a Deck with a 1S).

| Glasses address | Host address | Link |
|---|---|---|
| 169.254.2.1 | 169.254.2.10/24 | CDC NCM |
| 169.254.1.1 | 169.254.1.10/24 | CDC ECM |

TCP ports 52990-52999 are open:

| Port | Content |
|---|---|
| 52999 | Control RPC: request/response + unsolicited events (keys, temperature) |
| 52998 | IMU stream, 134-byte records, gyro rad/s + accel m/s^2 at ~1000 Hz, magic 28 36 |
| 52997 | Eye camera frames |
| 52996 | 120 Hz timestamp records |

Control frame on 52999: `msg_id (u16 BE) | length (u32 BE, bytes after this field) | txid (u32 BE) | body`.
Requests set the txid top bit (`id | 0x80000000`); responses echo it with the bit clear; unsolicited events have no
txid.
Body is protobuf-like:

- GET: `18 00`
- SET int: `1a 02 08 VV` (varint value; `1a <len> 08 <varint>` in general)
- SET float: `1a 05 0d <f32 LE>`
- Response: `22 <len> <nested>`; nested `12` = string, `10` = number, `08` = status (0 OK, 10001 rejected)
- Wire msg_id = 10000 + internal RPC id.

Known commands (cross-check sources before use; firmware 1.8.1 and 1.9.0 seen):

| Function | msg_id |
|---|---|
| get software version / config (calibration JSON) / id / DSP version | 0x271D / 0x271F / 0x2729 / 0x272D |
| set brightness 0-9 | 0x271C |
| set dimmer 0 clear, 1 shade, 2 theatre | 0x2727 |
| set display input mode 0 regular, 1 SBS | 0x2822 |
| set scene mode (0 buttons enabled, 1 disabled) | 0x2829 |
| key state change event (from glasses) | 0x272E |
| UltraWide get/set | 0x2825 / 0x2826 |
| native recenter | 0x2827 |
| spatial mode set/get (0 Anchor, 1 Follow, 2 Side View, 3 UltraWide) | 0x282c / 0x28b5 |
| aspect ratio get/set | 0x286a / 0x286b |
| screen-size FOV factor get/set (float) | 0x289d / 0x289e |
| screen distance get/set (float, metres) | 0x28a0 / 0x28a1 |
| translation get/set | 0x28a4 / 0x28a5 |
| stabilizer get/set | 0x28a6 / 0x28a7 |
| submit key event | 0x28b7 |

Colour temperature: msg_id not found yet. Andromeda's flat UltraWide is probably built from aspect ratio + distance +
FOV factor; unverified.

## Sources (read these, do not trust this summary blindly)

- GarfDev/xreal-one-control-panel: docs/REVERSE_ENGINEERING.md, docs/FIRMWARE_CAPABILITIES.md (best RPC table, firmware
  1.9.0; avoid anything that flashes MCU/DSP).
- georgehorrell/xreal-one-cli: Python CLI, wire format and command table, verified on One Pro fw 1.8.1.
- Skarian/one-xr (MIT, Kotlin): XrControlProtocol.kt, XrControlSession.kt, XrDeviceConfigParser.kt; fullest control +
  IMU library with fixture tests.
- kevindurb/xreal-linux: docs/findings.md, docs/xreal-link-messages.md (179 of 183 msg ids resolved from
  libnr_service.so), docs/handoff.md. SteamVR driver for XREAL 1S on a Deck + its own Decky plugin.
- andrewjlavoie/xreal-eye-io (Rust): control_socket.rs.

## Neighbours on the Deck

- wheaney/XRLinuxDriver + wheaney/decky-XRGaming (GPL-3.0): for the One they read only the IMU (52998) via
  rohitsangwan01/xreal_one_driver; the HID MCU path is disabled for One (`xreal_uses_hid_transport = false`), so they
  never
  write to 52999 (SBS toggle does not work on One). Breezy Vulkan renders the virtual screen and needs Anchor and
  stabilizer
  OFF on the glasses. Synergy: a profile "for XRGaming" (Follow + stabilizer off) vs "native" (Anchor) is the killer
  feature.
- kevindurb/xreal-linux: writes only display input mode (SBS on/off) around SteamVR sessions.
- Coexistence: they own 52998; this plugin owns 52999. Check that two clients on 52999 do not conflict.

## Plan (to be approved by the user)

1. Install pnpm@9 via mise on the Mac.
2. Protocol spike on the Mac with the glasses plugged into the Mac (macOS brings the USB NIC up by itself): a
   dependency-free
   Python module for 52999. Read-only getters first (version, id, config, spatial mode), then reversible setters
   (brightness, dimmer).
3. Deck SSH access: already exists, see below.
4. Plugin skeleton from SteamDeckHomebrew/decky-plugin-template: main.py wraps the protocol module, src/index.tsx is the
   QAM panel.
   Pure Python backend, so no Docker needed.
5. Deploy and debug on the Deck: build on the Mac, copy the plugin, restart plugin_loader (sudo); UI via the Steam
   client's CEF devtools.
6. Profiles: "for XRGaming" (Follow + stabilizer off) and "native" (Anchor), plus brightness and dimmer.

## Open decisions for the user

- Licence: MIT (write from scratch, Decky store OK), GPL-3.0 (may copy from XRGaming), or closed/paid like Andromeda
  (not in the Decky store; unverified rule).
- Can the glasses be plugged into the Mac for the spike, or only into the Deck?

## Steam Deck access

SSH targets and sudo: `AGENTS.local.md` (gitignored).
Decky Loader v3.3.1 in `~/homebrew`, root service `plugin_loader`. The Deck has python3 but no gcc/make.
logind KillUserProcesses=true: long jobs via `systemd-run --user`. The user installs plugins from ZIP in the Decky UI
themselves (Developer mode → Install Plugin from ZIP); a dev loop that copies into ~/homebrew/plugins needs sudo.

## Unchecked

- Python version embedded in the Decky Loader on the Deck. **Checked 2026-12-06 on the live Deck:** Decky Loader v3.3.1's
  `PluginLoader` is a PyInstaller build that embeds Python 3.14 (`libpython3.14.so.1.0`, `cpython-314` extension
  modules); plugin backends run on it. The Deck's system `python3` (3.14.6) is a separate interpreter.
- Whether XRGaming and this plugin conflict on the glasses.
- Command table cross-check between one-xr, xreal-one-cli and GarfDev for One Pro specifically (kevindurb tested a 1S).
