#!/bin/sh
# One-step install: sets up the tools in this folder (first time only), then adds the
# "klipp" skill to Claude Code (~/.claude/skills) and Codex (~/.codex/skills) if you use them.
# Run it again after moving this folder. Remove the skill by deleting those klipp folders.
set -eu
cd "$(dirname "$0")"
here="$(pwd -P)"
case "$here" in
  "/Volumes/Storage/AI Projects/"*) echo "This is the maintainer's own copy; its skill files are set up by hand."; exit 0 ;;
esac
[ "$(uname -s)" = Darwin ] || { echo "Sorry: this skill's setup needs a Mac."; exit 2; }
[ "$(uname -m)" = arm64 ] || { echo "Sorry: this skill's setup needs a Mac with Apple silicon (M1 or newer)."; exit 2; }
if [ ! -x ".runtime/env/bin/ffmpeg" ]; then
  echo "Setting up the tools in $here/.runtime (a few minutes, one time)..."
  sh ./bootstrap-mac.sh
fi
added=""
for app in "$HOME/.claude" "$HOME/.codex"; do
  [ -d "$app" ] || continue
  mkdir -p "$app/skills/klipp"
  cat > "$app/skills/klipp/SKILL.md" <<STUB
---
name: klipp
description: Edit local video files: collages, cutting sections, merging clips, photo slideshows, looping, converting to MP4, and the visual workspace (Klipp Studio).
---

This is a pointer. The skill is installed in "$here".

1. Read and follow "$here/klipp/SKILL.md".
2. Where it says "../run relative to this file", that means "$here/run". For a plain Klipp request run it with no arguments (keep it running) and give the printed local address.
STUB
  added="$added $app/skills/klipp"
done
if [ -z "$added" ]; then
  echo "Tools are ready, but no Claude Code or Codex folder was found."
  echo "Tell your AI assistant: read and follow $here/klipp/SKILL.md"
else
  echo "Installed the klipp skill:$added"
  echo "Start a new chat in your AI assistant to use it."
fi
