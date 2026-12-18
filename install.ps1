$ErrorActionPreference = "Stop"

# 把 video-downloader 安装到 Agent 用户技能目录
$src = Join-Path $PSScriptRoot "video-downloader"
if (-not (Test-Path (Join-Path $src "SKILL.md"))) { $src = $PSScriptRoot }
if (-not (Test-Path (Join-Path $src "SKILL.md"))) { throw "SKILL.md not found next to installer." }

$skillsDir = if ($env:OFFICE_RACCOON_SKILLS_DIR) { $env:OFFICE_RACCOON_SKILLS_DIR } elseif ($env:SKILL_INSTALL_DIR) { $env:SKILL_INSTALL_DIR } else { Join-Path $HOME ".office-raccoon\agent\skills" }
New-Item -ItemType Directory -Path $skillsDir -Force | Out-Null
$dest = Join-Path $skillsDir "video-downloader"
if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
Copy-Item -Recurse -Force $src $dest

Write-Host "Installed: $dest"
Write-Host "依赖检查: python -m pip install -U yt-dlp ; ffmpeg 需在 PATH（或设 FFMPEG_DIR）"
Write-Host "新会话中发送视频链接即可触发下载。"
