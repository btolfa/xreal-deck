# Proposal

## Why

On the Steam Deck, the only way to change XREAL One Pro settings (brightness, lens dimming, spatial mode) is the
glasses' own button menu. XRGaming users have to switch Anchor and the stabilizer off by hand before every session
and back on afterwards. A Quick Access Menu panel that talks to the glasses' control channel (TCP 52999) does this
from Game Mode in one tap, and saved profiles make switching between "for XRGaming" and "native" a single action.

## What Changes

- New pure-Python protocol client for the glasses' control channel (port 52999): framing, request/response
  matching by txid, unsolicited events skipped. Only commands listed in `docs/handoff.md` and cross-checked
  against at least two of its sources are sent. Nothing that flashes firmware is ever implemented.
- New Decky Loader plugin (MIT) built from `SteamDeckHomebrew/decky-plugin-template`: the Python backend wraps the
  client, and a QAM panel (`src/index.tsx`) shows connection state and device info, with controls for
  brightness (0-9), dimmer (clear/shade/theatre), spatial mode (Anchor/Follow/Side View/UltraWide) and the stabilizer.
- New profiles: named sets of settings stored in the plugin's settings dir. Two built-in profiles, "XRGaming"
  (Follow + stabilizer off) and "Native" (Anchor), plus saving the current settings as a new profile.
- A protocol spike on the Mac (glasses plugged into the Mac) verifies every command before the plugin uses it.

Out of scope: colour temperature (msg_id unknown), flat UltraWide (aspect/distance/FOV recipe unverified),
screen distance / FOV / aspect controls, the IMU (port 52998, owned by XRGaming), SBS toggle, Decky store submission.

## Capabilities

### New Capabilities

- `glasses-control`: connecting to the glasses over the USB network link, reading device info and current
  settings, and changing brightness, dimmer, spatial mode and stabilizer.
- `profiles`: saved named sets of glasses settings, the built-in profiles, and applying a profile.

### Modified Capabilities
<!-- none: no existing specs -->

## Impact

- New code: `py_modules/xreal_one.py` protocol module (stdlib only), `main.py`, `src/index.tsx`, `plugin.json`,
  `package.json`, `scripts/`, `tests/`, `LICENSE` (MIT).
- Tooling: pnpm@9 via mise on the Mac, Node 24 (already installed); no Docker (no custom binary backend).
- Deck: plugin installed under `~/homebrew/plugins`, runs as user `deck` (no `_root` flag). Fast deploy loop
  needs sudo on the Deck, which depends on pam_rssh setup in project mydeck; until then install from ZIP in the
  Decky UI.
- Coexistence: XRGaming/XRLinuxDriver use only port 52998, so no conflict on 52999 is expected; the spike checks
  whether the glasses accept a second simultaneous client on 52999.
