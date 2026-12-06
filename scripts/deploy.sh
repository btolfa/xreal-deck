#!/usr/bin/env bash
# Dev loop: package, copy to the Deck's ~/homebrew/plugins/xreal-deck, restart plugin_loader.
# sudo on the Deck goes through pam_rssh: the local agent socket is forwarded for the one ssh call that runs sudo.
#   DECK_HOST        ssh target, e.g. deck@steamdeck
#   SUDO_AGENT_SOCK  local agent socket holding the key pam_rssh accepts
# The user confirms the sudo with the agent (e.g. Touch ID). If sudo asks for a password, the forward did not work.
set -euo pipefail
: "${DECK_HOST:?set DECK_HOST}" "${SUDO_AGENT_SOCK:?set SUDO_AGENT_SOCK}"
cd "$(dirname "$0")/.."

scripts/package.sh >/dev/null
scp -q xreal-deck.zip scripts/deck-install.sh "$DECK_HOST:/tmp/"
# sshd leaves a stale socket behind, and -R onto it fails
ssh "$DECK_HOST" 'rm -f /home/deck/.ssh/sudo-agent.sock'
ssh -o ExitOnForwardFailure=yes -R "/home/deck/.ssh/sudo-agent.sock:$SUDO_AGENT_SOCK" "$DECK_HOST" \
  'sudo -S sh /tmp/deck-install.sh </dev/null; status=$?; rm /tmp/deck-install.sh; exit $status'
echo "deployed to $DECK_HOST"
