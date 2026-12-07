# XREAL Deck

A [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) plugin for the Steam Deck: change XREAL One Pro settings from the Quick Access Menu
in Game Mode, without the glasses' button menu.

- Brightness (0-9), dimmer (clear, shade, theatre), spatial mode (Anchor, Follow, Side View), stabilizer.
- UltraWide (off, 21:9, 16:18, 32:9) in Anchor mode, like the glasses' menu, applied when picked from a list.
- A Recenter button that moves the screen in front of you in Anchor mode (Follow already keeps it centred).
- Colour temperature (warm to cool, 9 levels), wear detection (off keeps the display on when the glasses are taken
  off), sleep timer (30 s to never).
- Current values are read from the glasses each time the panel opens, so changes made with the glasses' buttons show up.
- Profiles: apply a saved set of settings in one tap. Two built-ins, "XRGaming" and "Native", plus your own, saved
  from the current settings (brightness, dimmer, colour temperature, stabilizer, spatial mode, UltraWide).
- Firmware version and device id of the connected glasses.

The plugin talks to the glasses over their USB network control channel (TCP 169.254.2.1:52999). The protocol is
unofficial and reverse-engineered ([docs/protocol.md](docs/protocol.md)); the plugin sends only the getters and
setters listed there and never anything that updates firmware. It needs no root.

## Tested on

| Glasses | Firmware | Decky Loader |
|---|---|---|
| XREAL One Pro | 1.9.1.20260820191100 | v3.3.1 |

Other firmware may change the protocol; the panel shows the firmware version of the connected glasses.

Entering or leaving UltraWide and changing its format re-plug the glasses' display, so the host sees a new
resolution each time. After such a change the glasses refuse the next display change for about 3 s; the plugin
resends it until they accept.

## Install

From a release: Quick Access Menu → Decky → settings → General → turn on Developer mode, then Decky settings →
Developer → Install Plugin from URL, and paste the link to `xreal-deck.zip` from a
[release](https://github.com/btolfa/xreal-deck/releases). The "Download ZIP" of the repository does not work: it
has no built `dist/`.

From source:

1. Build the ZIP on a machine with [mise](https://mise.jdx.dev): `mise install && pnpm i && scripts/package.sh`.
   It writes `xreal-deck.zip` with one top-level `xreal-deck/` folder.
2. Copy `xreal-deck.zip` to the Deck.
3. On the Deck: Quick Access Menu → Decky → settings → General → turn on Developer mode.
4. Decky settings → Developer → Install Plugin from ZIP, and pick `xreal-deck.zip`.
5. Plug in the glasses and open XREAL Deck in the Quick Access Menu.

Uninstall from the Decky plugin list; it deletes the saved profiles too.

## With XRGaming

[XRGaming](https://github.com/wheaney/decky-XRGaming) draws its own virtual screen from the glasses' IMU stream (a
separate port) and works best with the glasses in Follow mode and their stabilizer off. Apply the "XRGaming" profile
before you turn XRGaming's virtual display on, and "Native" to go back to the glasses' own Anchor mode. Both plugins
can be connected to the glasses at the same time. Recenter and UltraWide act on the glasses' native modes, not on
XRGaming's virtual screen.

## Development

`mise install && mise run setup` installs the tools and git hooks; `mise run check` runs every check.
`scripts/deploy.sh` installs the current tree on a Deck over SSH (needs sudo on the Deck, see the script header).

## Acknowledgements

The protocol comes from the reverse-engineering work of others; [docs/protocol.md](docs/protocol.md) cross-checks every
command against them before it was verified on the glasses.

- [GarfDev/xreal-one-control-panel](https://github.com/GarfDev/xreal-one-control-panel): RPC ids recovered from the One
  firmware and the list of what is safe to touch.
- [georgehorrell/xreal-one-cli](https://github.com/georgehorrell/xreal-one-cli): wire format and command table,
  verified on a One Pro.
- [Skarian/one-xr](https://github.com/Skarian/one-xr): control protocol and session in Kotlin, with fixture tests.
- [kevindurb/xreal-linux](https://github.com/kevindurb/xreal-linux): message ids recovered from the XREAL host SDK.
- [andrewjlavoie/xreal-eye-io](https://github.com/andrewjlavoie/xreal-eye-io): control socket in Rust.

Thanks also to [Andromeda](https://afive.dk/andromeda), whose profiles and settings on macOS inspired this plugin,
[wheaney/decky-XRGaming](https://github.com/wheaney/decky-XRGaming), which this plugin is built to work alongside, and
[decky-plugin-template](https://github.com/SteamDeckHomebrew/decky-plugin-template), which it started from.

## License

MIT, see [LICENSE](LICENSE).
