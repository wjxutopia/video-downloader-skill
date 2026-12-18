# Copy this skill into the Agent user skills directory (no deps installed).
# Safe: running from the installed copy is a no-op instead of deleting itself.
$ErrorActionPreference = "Stop"

$src = Join-Path $PSScriptRoot "video-downloader"
if (-not (Test-Path (Join-Path $src "SKILL.md"))) { $src = $PSScriptRoot }
if (-not (Test-Path (Join-Path $src "SKILL.md"))) { throw "SKILL.md not found next to installer." }

$skillsDir = if ($env:OFFICE_RACCOON_SKILLS_DIR) { $env:OFFICE_RACCOON_SKILLS_DIR } elseif ($env:SKILL_INSTALL_DIR) { $env:SKILL_INSTALL_DIR } else { Join-Path $HOME ".office-raccoon\agent\skills" }
New-Item -ItemType Directory -Path $skillsDir -Force | Out-Null
$dest = Join-Path $skillsDir "video-downloader"

$srcReal = (Resolve-Path $src).Path
if (Test-Path $dest) {
  $destReal = (Resolve-Path $dest).Path
  if ($srcReal -eq $destReal) {
    Write-Host "Source equals destination ($dest); nothing to copy."
    exit 0
  }
}

$tmp = Join-Path $skillsDir ".video-downloader.tmp"
if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
Copy-Item -Recurse -Force $src $tmp
if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
Move-Item -Path $tmp -Destination $dest

Write-Host "Installed: $dest"
Write-Host "Dependencies: python -m pip install -U yt-dlp yt-dlp-ejs ; ffmpeg on PATH (or FFMPEG_DIR)"
