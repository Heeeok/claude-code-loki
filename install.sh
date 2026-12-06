#!/usr/bin/env bash
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.claude/skills/loki"

mkdir -p "$HOME/.claude/skills"

if [ -d "$DEST" ]; then
  BACKUP="$DEST.bak.$(date +%s)"
  mv "$DEST" "$BACKUP"
  echo "Backed up $DEST to $BACKUP."
fi

cp -r "$SRC/skills/loki" "$DEST"
echo "Installed Loki in $DEST."
echo 'In a Claude Code session, type /loki or ask "What did the other forks do?"'
