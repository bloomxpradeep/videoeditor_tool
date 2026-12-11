#!/usr/bin/env bash
# Install Reel Studio's Claude Code skills from this clone into ~/.claude/skills/ (Studio jobs load user skills).
# Each studio/skills/<name>/ is copied, with __PIPELINE__ pointing at this clone's studio/pipelines/ai_ad.
# The skills are generated from the repo, so re-running refreshes them (edit the repo copy, not ~/.claude/skills).
#
#   bash scripts/install-studio-skills.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PIPELINE="$REPO_ROOT/studio/pipelines/ai_ad"

for src in "$REPO_ROOT"/studio/skills/*/; do
  [[ -f "$src/SKILL.md" ]] || continue
  name="$(basename "$src")"
  dest="$HOME/.claude/skills/$name"
  mkdir -p "$dest"
  cp -R "$src/." "$dest/"
  # '#' as the sed delimiter: the path has slashes; escape any '#' or '&' in it
  esc="$(printf '%s' "$PIPELINE" | sed 's/[#&\\]/\\&/g')"
  # -i.bak works with both BSD sed (macOS) and GNU sed (Git Bash on Windows); drop the backup after
  sed -i.bak "s#__PIPELINE__#$esc#g" "$dest/SKILL.md" && rm -f "$dest/SKILL.md.bak"
  # Windows (Git Bash): Python is `python` there, not `python3`
  case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*)
    sed -i.bak 's/python3 /python /g' "$dest/SKILL.md" && rm -f "$dest/SKILL.md.bak" ;;
  esac
  echo "  skill $name -> ~/.claude/skills/$name"
done
