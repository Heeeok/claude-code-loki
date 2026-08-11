#!/usr/bin/env bash
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.claude/skills/loki"

mkdir -p "$HOME/.claude/skills"

if [ -d "$DEST" ]; then
  BACKUP="$DEST.bak.$(date +%s)"
  mv "$DEST" "$BACKUP"
  echo "기존 $DEST 는 $BACKUP 으로 백업"
fi

cp -r "$SRC/skills/loki" "$DEST"
echo "설치 완료: $DEST"
echo "Claude Code 세션에서 /loki 를 입력하거나 \"다른 포크가 뭘 했는지 확인해줘\" 라고 요청하세요."
