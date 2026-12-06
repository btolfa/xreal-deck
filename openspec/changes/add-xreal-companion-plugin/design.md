# Design

## Context

Greenfield repo: only `docs/handoff.md` (protocol notes, sources) exists. See proposal.md for motivation and specs/
for the behavior contract.

Constraints found while planning:

- `SteamDeckHomebrew/decky-plugin-template` (checked 2026-12-06): `main.py` with `class Plugin` (async methods are
  callable from TS via `@decky/api` `callable`), `decky.emit` for backend→frontend events,
  `decky.DECKY_PLUGIN_SETTINGS_DIR`, `py_modules/` on the backend's import path, `plugin.json` flags
  `["debug", "_root"]`, rollup build, pnpm v9 required.
- The template lists `@rollup/rollup-linux-x64-musl` as a plain devDependency (os linux, cpu x64); `pnpm i` on a
  Mac arm64 likely fails on it. Unverified.
- Python inside Decky Loader on the Deck: version unknown. The Mac spike runs Python 3.13.
- The protocol is unofficial; msg_ids come from community sources that disagree in places (handoff "Sources").
- Deck: no compiler; sudo works via pam_rssh + Touch ID on the Mac (forward in `AGENTS.local.md`); plugin install
  from ZIP via the Decky UI works without sudo.

## Goals / Non-Goals

**Goals:**

- One protocol module, stdlib only, used unchanged by the Mac spike CLI and by the plugin backend.
- Every command the plugin sends is verified on the real glasses during the spike first.

**Non-Goals:**

- Decky store packaging and CI, custom binary backend, Docker-based `decky` CLI builds.
- Supporting XREAL Air-series (HID protocol) or other One-series models beyond what works by accident.

## Decisions

### Protocol module: `py_modules/xreal_one.py`, asyncio, stdlib only

Framing (`msg_id u16 BE | len u32 BE | txid u32 BE | body`), the minimal protobuf-like body codec (varint int,
f32, nested response with status/number/string) and an async client. Lives in `py_modules/` so Decky imports it
without path hacks; the spike runs it on the Mac as `uv run python -m xreal_one <cmd>` with `py_modules` on the path.
Code stays Python 3.11-compatible until the Deck's version is known.

- Alternative: copy one-xr (Kotlin) or xreal-one-cli (Python) code. Rejected: we need ~150 lines; reading them as
  references is enough, and writing from scratch keeps the MIT licence clean.

### Allow-list as the only API

The module exposes named operations only (`get_version`, `get_id`, `get_spatial_mode`, `set_brightness`, ...),
backed by one table `name → msg_id`. There is no public "send raw msg_id" function, so no input from the UI can
reach a command outside the table (spec: Command allow-list). The spike CLI uses the same table.

- Alternative: generic `request(msg_id, body)` exposed to the CLI for exploration. Rejected: exploration of
  unknown ids is exactly what the project rules forbid.

### One persistent connection with a reader task

The backend holds at most one TCP connection to 169.254.2.1:52999. A reader task parses frames and resolves the
pending future whose txid matches; frames without a txid (events) are logged and dropped (spec: Unsolicited
events). On EOF or socket error the reader fails all pending futures, clears the connection and calls
`decky.emit("connection", false)`. Frontend calls `get_state` on panel open, which connects if needed (2 s
connect timeout) and returns connection state, device info and readable settings. Requests time out after 2 s; no
retries.

- Alternative: a new connection per request plus frontend polling. Rejected: unplug detection needs polling
  anyway, and events arriving on a fresh socket still need the same dispatch code.

### Every setting read from the glasses

The Mac spike found getters for brightness and dimmer (`docs/protocol.md`), so the backend keeps no setting state:
`get_state` reads all four from the glasses.

### Profiles: one JSON file in `DECKY_PLUGIN_SETTINGS_DIR`

`profiles.json` holds user profiles only; built-ins are constants in code. Writes go to a temp file and
`os.replace` so a crash never leaves a half-written file. A file that fails to parse is an error shown in the
panel, not silently reset. `_uninstall` deletes the file.

### No root

Drop `_root` from `plugin.json`: the backend needs only a TCP socket on the link-local network. Keep `debug`
during development.

### Frontend: `src/index.tsx` with `@decky/ui` stock components

`PanelSection`/`PanelSectionRow`, `SliderField` (brightness), `Dropdown` (dimmer, spatial mode, profiles),
`ToggleField` (stabilizer), `ButtonItem` (apply, save, delete). One `callable` per backend method;
`addEventListener("connection", ...)` for unplug.

### Packaging and deploy

`pnpm build` produces `dist/index.js`. `scripts/package.sh` zips `dist/`, `main.py`, `py_modules/`,
`plugin.json`, `package.json`, `LICENSE`, `README.md` into `xreal-deck/` inside `xreal-deck.zip` for "Install Plugin
from ZIP". `scripts/deploy.sh` copies the same tree into `~/homebrew/plugins/xreal-deck` and
restarts `plugin_loader`. UI is debugged via the Steam client CEF devtools (Decky "Allow Remote CEF Debugging").

### Tests

`tests/test_xreal_one.py` with stdlib `unittest`: frame encode/decode and response parsing against byte fixtures
captured during the spike, plus the reader dispatch with an interleaved event. Run with `uv run python -m unittest`.

## Risks / Trade-offs

- [msg_ids differ on One Pro firmware vs the 1S / 1.9.0 tables] → spike verifies every allow-listed command
  on the user's glasses before the plugin uses it; anything unverified is removed from the allow-list.
- [Glasses allow only one client on 52999, or a second client kicks the first] → spike opens two connections at
  once; if it conflicts, the panel holds the connection only while open and releases it on close. Spike: both
  clients work, so the backend keeps its connection open.
- [Unknown setter direction for stabilizer (0x28a6 vs 0x28a7)] → spike reads both ids with GET first;
  only the one that answers to GET is the getter. Spike: 0x28a6 is the getter; GET to 0x28a7 acted as a set to 0.
- [Firmware update changes the protocol] → firmware version is shown in the panel; the README states the
  firmware versions it was tested on.
- [Decky's Python older than 3.11] → check on the Deck before writing the backend; the module avoids newer syntax.
- [No brightness getter] → resolved: the spike verified getters for brightness and dimmer.

## Migration Plan

New plugin, nothing to migrate. Rollback: uninstall in the Decky UI (removes profiles.json).

## Open Questions

- Resolved: Decky Loader v3.3.1 on the Deck embeds Python 3.14 (`docs/handoff.md`).
- Resolved: the spike found brightness and dimmer getters; "Write-only settings" is replaced by the readback
  requirement.
