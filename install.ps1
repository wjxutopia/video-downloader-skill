# Copy this skill into the Agent user skills directory (no deps installed).
# Safe: running from the installed copy is a no-op instead of deleting itself.
# Exclusions kept in sync with bootstrap_agent_install.py; backup-then-replace with rollback.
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
$bak = Join-Path $skillsDir ".video-downloader.bak"
if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
if (Test-Path $bak) { Remove-Item -Recurse -Force $bak }
# robocopy: /XD excludes dirs by name anywhere in the tree; exit codes 0-7 are success
robocopy $src $tmp /E /XD .git downloads __pycache__ /XF *.pyc /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy failed with exit code $LASTEXITCODE" }
$global:LASTEXITCODE = 0
if (Test-Path $dest) { Move-Item -LiteralPath $dest -Destination $bak }
try {
  Move-Item -LiteralPath $tmp -Destination $dest
} catch {
  if (Test-Path $bak) { Move-Item -LiteralPath $bak -Destination $dest }
  throw
}
if (Test-Path $bak) { Remove-Item -Recurse -Force $bak }

Write-Host "Installed: $dest"
Write-Host "Dependencies: python -m pip install -U yt-dlp yt-dlp-ejs ; ffmpeg on PATH (or FFMPEG_DIR)"