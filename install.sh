#!/usr/bin/env bash
#
# Symlink Claude Code and GitHub Copilot CLI at this repo's shared config.
# Idempotent: re-running is safe. Existing non-symlink targets are backed up.
#
set -euo pipefail

DOTFILES="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

link() {
  local src="$1" dest="$2"
  mkdir -p "$(dirname "$dest")"
  if [ -L "$dest" ] && [ "$(readlink "$dest")" = "$src" ]; then
    echo "ok    $dest"
    return
  fi
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    mv "$dest" "$dest.bak.$(date +%s)"
    echo "backup $dest -> $dest.bak.*"
  fi
  ln -s "$src" "$dest"
  echo "link  $dest -> $src"
}

link "$DOTFILES/skills"                  "$HOME/.claude/skills"
link "$DOTFILES/skills"                  "$HOME/.copilot/skills"
link "$DOTFILES/copilot-instructions.md" "$HOME/.copilot/copilot-instructions.md"
link "$DOTFILES/copilot-instructions.md" "$HOME/.claude/CLAUDE.md"

# Second Claude config dir (team seat used for routines); shares everything but plugins and settings.
TEAMB="$HOME/.claude-teamB"
if [ -d "$TEAMB" ]; then
  link "$DOTFILES/skills"                  "$TEAMB/skills"
  link "$DOTFILES/copilot-instructions.md" "$TEAMB/CLAUDE.md"
  link "$HOME/.claude/output-styles"       "$TEAMB/output-styles"
  link "$HOME/.claude/projects"            "$TEAMB/projects"
  link "$HOME/.claude/agents"              "$TEAMB/agents"
fi

# Stop hook on the main account: a reply that ends with a question gets asked in a popup instead.
# A missing script makes python3 exit with 2, which Claude Code reads as a block, hence "|| true".
SETTINGS="$HOME/.claude/settings.json"
if [ -f "$SETTINGS" ] && ! grep -q 'ask-popup.py' "$SETTINGS"; then
  jq --arg cmd "python3 \"$DOTFILES/hooks/ask-popup.py\" || true" \
    '.hooks.Stop += [{hooks: [{type: "command", command: $cmd}]}]' "$SETTINGS" > "$SETTINGS.tmp"
  cat "$SETTINGS.tmp" > "$SETTINGS" && rm "$SETTINGS.tmp"
  echo "hook  ask-popup.py"
else
  echo "ok    ask-popup.py"
fi

# OHF Sage reviewer agent (github.com/chrisuthe/ohf-sage). Its corpus path ships project relative, so point it at the install.
SAGE="$HOME/.claude/agents"
if [ ! -f "$SAGE/ohf-sage.md" ] || [ "${1:-}" = "--update-sage" ]; then
  mkdir -p "$SAGE"
  if gh release download -R chrisuthe/ohf-sage -p 'ohf-sage*' -D "$SAGE" --clobber; then
    sed -i '' "s#\.claude/agents/ohf-sage-corpus\.jsonl#$SAGE/ohf-sage-corpus.jsonl#g" "$SAGE/ohf-sage.md"
    echo "sage  $SAGE/ohf-sage.md"
  else
    echo "skip  ohf-sage: download failed (gh auth or network)"
  fi
else
  echo "ok    $SAGE/ohf-sage.md"
fi

# Serves ~/.claude-teamB/routine-reports on port 8765 for the T3 side panel, read-only to other machines.
# Copied, not linked: launchd skips symlinked plists at login.
AGENT="$HOME/Library/LaunchAgents/local.routine-reports.plist"
if ! cmp -s "$DOTFILES/routines/launchd/local.routine-reports.plist" "$AGENT"; then
  mkdir -p "$HOME/.claude-teamB/routine-reports"
  launchctl bootout "gui/$(id -u)" "$AGENT" 2>/dev/null || true
  cp "$DOTFILES/routines/launchd/local.routine-reports.plist" "$AGENT"
  launchctl bootstrap "gui/$(id -u)" "$AGENT"
  echo "load  $AGENT"
else
  echo "ok    $AGENT"
fi

echo "Done."
