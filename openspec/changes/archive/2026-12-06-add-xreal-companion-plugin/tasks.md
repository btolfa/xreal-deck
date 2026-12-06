# Tasks

## 1. Access and tooling

- [x] 1.1 Get this MacBook's SSH key authorized on the Deck (user action: append the gpg-agent ED25519 key to `~deck/.ssh/authorized_keys`) and verify `ssh <target> true` succeeds for both the LAN and the Tailscale target in `AGENTS.local.md`
- [x] 1.2 Find the Python version used by Decky Loader's plugin backend on the Deck (inspect the `plugin_loader` binary/service) and record it in `docs/handoff.md` "Unchecked"; verify the recorded version comes from the live Deck
- [x] 1.3 Install pnpm@9 via mise for this repo (`mise.toml`) and verify `pnpm --version` prints 9.x inside the repo

## 2. Protocol module and Mac spike

- [x] 2.1 Cross-check the allow-listed msg_ids (version, id, brightness set, dimmer set, spatial mode get/set, stabilizer get/set) against one-xr, xreal-one-cli and GarfDev; write the table with sources into `docs/protocol.md` and verify each id is confirmed by at least two sources or marked unconfirmed
- [x] 2.2 Write `py_modules/xreal_one.py`: frame codec, body codec (varint, f32, nested response), allow-list table, async client with reader task, txid dispatch, 2 s timeouts; verify `uv run python -m unittest tests/test_xreal_one.py` passes for encode/decode and an interleaved-event dispatch test using byte examples from the sources, and add `extra-paths = ["py_modules"]` to `ty.toml` so `mise run check` type-checks it
- [x] 2.3 Add a `python -m xreal_one` CLI over the allow-listed operations only; verify `--help` lists no raw-send command
- [x] 2.4 Spike, glasses on the Mac, read-only: run version, id, spatial mode get and both stabilizer ids with GET; verify answers are sane, record the raw frames as fixtures in `tests/fixtures/`, and note the One Pro firmware version in `docs/protocol.md`
- [x] 2.5 Spike, reversible setters: set brightness, dimmer, spatial mode, stabilizer and set each back; verify the visible effect on the glasses and the status 0 answers, add the frames to fixtures, and drop any command that misbehaves from the allow-list
- [x] 2.6 Spike, two clients: open two connections to 52999 at once and send a getter on each; verify and record in `docs/protocol.md` whether both work (decides whether the panel keeps the connection open, per design risks)
- [x] 2.7 Check for a brightness or dimmer getter in the sources; if one is verified on the glasses, update the "Write-only settings" requirement in `specs/glasses-control/spec.md` before group 4; verify the decision is recorded in `docs/protocol.md`
- [x] 2.8 Extend the unit tests with the recorded fixtures; verify `uv run python -m unittest` passes

## 3. Plugin skeleton

- [x] 3.1 Copy decky-plugin-template files (`main.py`, `src/`, `plugin.json`, `package.json`, `pnpm-lock.yaml`, `rollup.config.js`, `tsconfig.json`, `decky.pyi`, `.gitignore`), set name "XREAL Deck", author, flags `["debug"]` (no `_root`), MIT `LICENSE`; verify `plugin.json` has no `_root`
- [x] 3.2 Make `pnpm i && pnpm build` work on the Mac (remove `@rollup/rollup-linux-x64-musl` if it blocks install); verify `dist/index.js` is produced
- [x] 3.3 Write `scripts/package.sh` that builds `xreal-deck.zip` with a top-level `xreal-deck/` folder; verify the zip lists `dist/index.js`, `main.py`, `py_modules/xreal_one.py`, `plugin.json`, `LICENSE`
- [x] 3.4 Write `scripts/deploy.sh` (sudo on the Deck via the pam_rssh forward, `AGENTS.local.md`) that copies the tree to `~/homebrew/plugins/xreal-deck` and restarts `plugin_loader`
- [x] 3.5 Deploy the skeleton with `scripts/deploy.sh` and verify the empty panel shows in the QAM and the backend log in `~/homebrew/logs/xreal-deck/` shows `_main` started; change the panel title, deploy again and verify the change shows up after one run
- [x] 3.6 Add TS gates to `mise.toml`/`hk.pkl` (Dev Quality Gates phase B): Oxlint + oxfmt (pre-commit), `tsc --noEmit` with `strict` and Knip (pre-push), OSV-Scanner on `pnpm-lock.yaml` (`check`), latest versions checked at adoption; baseline the template code with safe autofix or narrow exceptions and verify each step fails on a planted violation
- [x] 3.7 Add ShellCheck to `hk.pkl` pre-commit for `scripts/package.sh` and `scripts/deploy.sh`; verify it fails on a planted unquoted variable

## 4. Backend: glasses control

- [x] 4.1 In `main.py`, hold one client; implement `get_state` (connect with 2 s timeout, device info, brightness, dimmer, spatial mode, stabilizer, all read from the glasses per 2.7) and emit `connection` false on disconnect; verify with a unit test using a fake TCP server on localhost: connect, read state, server close → event emitted
- [x] 4.2 Implement `set_brightness`, `set_dimmer`, `set_spatial_mode`, `set_stabilizer` returning ok or the error (status or timeout), no retries; verify unit tests for accept, reject (status 10001) and timeout against the fake server

## 5. Profiles

- [x] 5.1 Add built-in profiles and `profiles.json` storage in `DECKY_PLUGIN_SETTINGS_DIR` (atomic write, parse error surfaced, file deleted in `_uninstall`); verify unit tests for save, duplicate name refused, delete, built-ins not deletable, corrupt file reported
- [x] 5.2 Implement `apply_profile` in order dimmer, brightness, stabilizer, spatial mode, stopping at the first failure and returning applied/failed; verify unit tests for full success, a rejection midway (later settings not sent) and partial profiles leaving other settings untouched
- [x] 5.3 Implement `save_current_profile` with all four settings read from the glasses (2.7); verify a unit test for the saved settings

## 6. QAM panel

- [x] 6.1 Build `src/index.tsx`: connection status, firmware/id, brightness slider, dimmer and spatial mode dropdowns, stabilizer toggle, all disabled when not connected, errors shown inline; verify `pnpm build` passes and type-checks
- [x] 6.2 Add the profile section: list, apply, save current (name input), delete for user profiles; verify `pnpm build` passes
- [x] 6.3 Write `README.md`: what it does, tested firmware, install from ZIP, coexistence with XRGaming (use the "XRGaming" profile); verify the install steps match `scripts/package.sh` output
- [x] 6.4 While the panel shows "Not connected", retry the connection 3 s after each failed attempt; verify on the Deck that replugging the glasses with the panel open shows "Connected" without a tap

## 7. Verify on the Deck

- [x] 7.1 Install `xreal-deck.zip` from `scripts/package.sh` via Decky "Install Plugin from ZIP" (user action), the path the README documents; verify the panel shows in the QAM
- [x] 7.2 On the Deck with glasses plugged in, walk every glasses-control scenario (connect, unplug, info, each setter, reject/timeout via log) and verify each against `specs/glasses-control/spec.md`
- [x] 7.3 Walk every profiles scenario including reboot persistence and uninstall cleanup; verify against `specs/profiles/spec.md` (uninstall cleanup skipped on the Deck by the user's call; covered by `test_uninstall_removes_file`)
- [x] 7.4 With XRGaming enabled, apply "XRGaming" and start a game; verify the virtual screen works and XRGaming's IMU stream is unaffected (skipped by the user's call: XRGaming is not installed on the Deck; unverified)

## Workflow follow-up

- Archive the change after the Deck walkthrough passes.
