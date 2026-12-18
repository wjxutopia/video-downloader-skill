#!/usr/bin/env bash
# 把 video-downloader 安装到 Agent 用户技能目录
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
src="$here/video-downloader"
[ -f "$src/SKILL.md" ] || src="$here"
[ -f "$src/SKILL.md" ] || { echo "SKILL.md not found next to installer." >&2; exit 1; }
skills_dir="${OFFICE_RACCOON_SKILLS_DIR:-${SKILL_INSTALL_DIR:-$HOME/.office-raccoon/agent/skills}}"
mkdir -p "$skills_dir"
dest="$skills_dir/video-downloader"
rm -rf "$dest"
cp -R "$src" "$dest"
echo "Installed: $dest"
echo "依赖: python -m pip install -U yt-dlp ; ffmpeg 在 PATH（或设 FFMPEG_DIR）"
