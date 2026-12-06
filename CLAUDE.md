# xreal-deck

Decky Loader plugin for the Steam Deck: a companion app for XREAL One Pro glasses (profiles, brightness, dimmer, spatial
modes)
over the glasses' TCP control channel 52999.

Start with [docs/handoff.md](docs/handoff.md): protocol, sources, Deck access, plan and open decisions.

- The protocol is unofficial. Send only commands from the handoff's sources; read-only getters before setters; never
  anything that flashes firmware.
- Steam Deck facts live in project mydeck on the Mac mini; check the live Deck over SSH before acting on a doc.
