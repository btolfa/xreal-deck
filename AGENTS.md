# xreal-deck

Decky Loader plugin for the Steam Deck: a companion app for XREAL One Pro glasses (profiles, brightness, dimmer, spatial
modes)
over the glasses' TCP control channel 52999.

Start with [docs/handoff.md](docs/handoff.md): protocol, sources, Deck access, plan and open decisions.

- The protocol is unofficial. Send only commands from the handoff's sources; read-only getters before setters; never
  anything that flashes firmware.
- `AGENTS.local.md`, kept out of git, holds Steam Deck access (SSH targets, sudo, where Deck facts live) and where
  private findings go. Read it before touching the Deck or writing down a finding.

@AGENTS.local.md

## Checks

- Setup: `mise install && mise run setup` (installs the pinned tools and the git hooks).
- `mise run check` runs every check; a change is not done until it passes. There is no CI yet, so the hooks and this
  command are the only gate: never commit or push with `--no-verify`.
- Never disable a lint rule to get a change through. An exception is narrow (one path, one rule), carries a reason in a
  comment, and needs the user's decision.
