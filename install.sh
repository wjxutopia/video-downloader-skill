#!/usr/bin/env bash
# Copy this skill into the Agent user skills directory (no deps installed).
# Safe: running from the installed copy is a no-op instead of deleting itself.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
src="$here/video-downloader"
[ -f "$src/SKILL.md" ] || src="$here"
[ -f "$src/SKILL.md" ] || { echo "SKILL.md not found next to installer." >&2; exit 1; }

skills_dir="${OFFICE_RACCOON_SKILLS_DIR:-${SKILL_INSTALL_DIR:-$HOME/.office-raccoon/agent/skills}}"
mkdir -p "$skills_dir"
dest="$skills_dir/video-downloader"
src_real="$(cd "$src" && pwd -P)"
if [ -d "$dest" ]; then
  dest_real="$(cd "$dest" && pwd -P)"
  if [ "$src_real" = "$dest_real" ]; then
    echo "Source equals destination ($dest); nothing to copy."
    exit 0
  fi
fi
tmp="$skills_dir/.video-downloader.tmp"
rm -rf "$tmp"
cp -R "$src" "$tmp"
rm -rf "$dest"
mv "$tmp" "$dest"
echo "Installed: $dest"
echo "Dependencies: python -m pip install -U yt-dlp yt-dlp-ejs ; ffmpeg on PATH (or FFMPEG_DIR)"
