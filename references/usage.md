# video-downloader 使用参考

上游项目：https://github.com/yt-dlp/yt-dlp （Unlicense，开源）。本技能是其 CLI 的薄封装；本文档中的参数已于 2026-12-18 对照官方 README 核对（yt-dlp 2026.12.12）。

## 依赖（通用，跨平台）

- Python ≥ 3.11（系统 python 或 Agent 受管解释器均可；现行 yt-dlp 要求 ≥ 3.11），`yt-dlp`（`python -m pip install -U yt-dlp`，建议保持最新）
- `yt-dlp-ejs`：YouTube n-challenge 本地求解器（`python -m pip install -U yt-dlp-ejs`）；缺失时 YouTube 可能缺部分格式
- `ffmpeg`：合并分离的音视频流、音频转码、内嵌字幕必需。三选一：① 系统安装并加入 PATH；② 设 `FFMPEG_DIR` 指向其目录；③ `python -m pip install imageio-ffmpeg`（自带 ffmpeg，脚本自动识别，免管理员）。脚本还会自动扫描常见安装位置（Windows `C:\ffmpeg\bin`、`%LOCALAPPDATA%\ffmpeg\bin`、Program Files；macOS `/opt/homebrew/bin`、`/usr/local/bin`；Linux `/usr/bin`、`/snap/bin`）。
- `ffprobe`（随 ffmpeg 发行）：可选，用于下载后完整性校验；缺失只跳过校验（`verify_skipped`，验收不判失败）
- JS 运行时（deno / node / quickjs / bun 任一）：新版 yt-dlp 完整解析 YouTube 需要；脚本自动探测并启用（deno 优先，其次 node——含 Agent 受管 Node `BOX_AGENT_NODE` 或 PATH 中的 node，再次 quickjs、bun），无需手动配置。旧版 yt-dlp 不支持 `--js-runtimes` 时自动降级并提示升级
- 网络：中国大陆访问 YouTube/X 等需自备代理（`--extra --proxy ...`）

## download_video.py 参数

| 参数 | 说明 | 默认 |
|---|---|---|
| `url` | 视频页/播放列表链接 | 必填 |
| `-o, --outdir` | 输出目录 | `./downloads`（当前工作目录下） |
| `-q, --quality` | `best` / `worst` / 数字高度上限（1080/720/480/360…） | `1080` |
| `--audio-only` | 只提取音频 | 关 |
| `--audio-format` | mp3/m4a/opus/flac/wav | mp3 |
| `--playlist` | 下载整个播放列表 | 关（单视频） |
| `--playlist-items` | 条目范围，如 `1:5`、`1,3,7`（隐含 `--playlist`） | 无 |
| `--filename` | yt-dlp 输出模板 | `%(title).120B [%(id)s].%(ext)s` |
| `--subs` | 字幕语言，如 `zh.*,en` | 无 |
| `--auto-subs` | 用自动生成字幕（需配合 `--subs`） | 关 |
| `--embed-subs` | 字幕内嵌进视频（需配合 `--subs`，需 ffmpeg） | 关 |
| `--cookies-from-browser` | 浏览器 cookies，支持 `BROWSER[+KEYRING][:PROFILE][::CONTAINER]`，如 chrome / firefox:default（须用户同意） | 无 |
| `--cookies-file` | Netscape cookies.txt 路径 | 无 |
| `--list-formats` | 只列可用格式不下载（无需 ffmpeg）；默认只列当前视频，带 list= 的 URL 加 `--playlist` 才逐条枚举 | 关 |
| `--skip-verify` | 跳过 ffprobe 校验 | 关 |
| `--extra ...` | 其余参数原样透传 yt-dlp（放最后） | 无 |

固定策略：`--newline --progress` 实时进度、30s 网络超时、重试 5 次、分片并发 4、Windows 兼容文件名（仅 Windows）、`--no-abort-on-error`（播放列表单项失败不中断）、`--print after_move:VIDEO_FILE:`（精确定位成品文件）、子进程强制 UTF-8（`-X utf8`，中文文件名不乱码）、URL 必须 http(s):// 且以 `--` 与选项分隔（防注入）、敏感参数回显掩码（含 `--flag=value` 形式与 URL 内嵌凭据）。单视频不做预解析（标题/解析器从 after_move 捕获）；仅播放列表先 flat 解析做 >20 条守卫。同一输出目录请串行下载，避免同名 `.part` 竞争。

## 清晰度选择逻辑（默认 1080）

```
bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a] / bestvideo[height<=1080]+bestaudio / best[height<=1080] / best
```

优先 H.264/mp4+m4a 组合，ffmpeg 合并为 mp4；无 mp4 时回退任意编码再合并 mp4；仍无则取 ≤1080p 的渐进式流。要绝对最高画质用 `-q best`（可能得到 webm/mkv，属正常）。

## 结果 JSON（stdout 最后一行 `RESULT_JSON {...}`）

```json
{
  "ok": true,
  "url": "...", "title": "...", "extractor": "Youtube",
  "output_dir": "...",
  "files": [{"path": "...", "size_bytes": 123, "duration_seconds": 19.0,
             "streams": ["video:h264", "audio:aac"], "verified": true}]
}
```

- `verified=true`：ffprobe 确认可解码、时长>0、流构成符合下载模式（视频需 video+audio 齐全；`--audio-only` 需 audio）。源本身无音轨会标 `verified:false` 并在 `verify_note` 注明，可人工确认。
- `verify_skipped=true`：环境缺 ffprobe，跳过校验（验收不判失败）。
- `skipped=true`：目标文件已存在且 yt-dlp 跳过下载（行为随版本/格式而异）；路径仍返回。
- `ok=false`：必附 `error`、`hint`（可执行建议）；下载阶段失败另附 `log_tail`（最后 15 行日志）。
- 播放列表部分失败：`ok=false, partial=true`，`failed_entries` 给出失败条数，已成功文件仍列出。

## 常见错误对照

| 症状 | 处理 |
|---|---|
| `Sign in to confirm…` / 需要登录 | 经用户同意用 `--cookies-from-browser chrome`（或 edge/firefox）；或让用户导出 cookies.txt 后 `--cookies-file` |
| HTTP 403 | 先 `pip install -U yt-dlp`；仍失败考虑 cookies / 换网络 |
| HTTP 429 | 限流：等待重试；`--extra -N 1` 降并发 |
| `Video unavailable` / 地区限制 | 换对应地区代理网络；`--extra --proxy http://127.0.0.1:7890` |
| `Unsupported URL` | 升级 yt-dlp；确认是视频页链接（频道/主页不支持） |
| `ffmpeg not found` | 安装 ffmpeg 加 PATH，或设 `FFMPEG_DIR` |
| 连接超时（YouTube/Twitter 等） | 中国大陆网络需代理/VPN；由用户自备 |
| DRM 保护 | 无法下载，明确告知，不绕过 |
| 下载很慢 | 站点限速属正常；可 `--extra -N 8` 提高分片并发（仍受站点限制） |
| 重复下载同一文件 | 预合并格式默认跳过已存在文件；分离流可能重下并覆盖成品。`--extra --no-overwrites` 尽量避免覆盖（可能带 `skipped:true`） |
| `ImportError: Only Python 3.11+` | 现行 yt-dlp 要求 Python ≥ 3.11：升级 Python 或改用 Agent 受管解释器 |
| `--extra` 报缺 url | `--extra` 会吞掉其后所有参数，URL 必须放在 `--extra` 之前 |
| 无 ffmpeg 想先看格式 | `--list-formats` 不需要 ffmpeg；`--extra --proxy` 也会正常透传 |

## 平台注意

- **Bilibili**：普通视频可下；大会员/付费内容需 cookies；多 P 合集默认只下第 1 P，整个合集用 `--playlist`（>20 个会被拦截，需 `--playlist-items` 或用户确认）；部分高清格式需登录 cookies。
- **YouTube**：可能触发「确认你不是机器人」，需 cookies；部分格式为分离流，靠 ffmpeg 合并；无字幕需求可不加 `--subs`。
- **抖音/快手**：分享短链（v.douyin.com 等）一般可直接解析；失败先升级 yt-dlp。
- **X/Twitter、TikTok、Vimeo、Niconico** 等均在 yt-dlp 支持列表；完整站点列表见上游 `supportedsites.md`。

## 安装、升级与自检

推荐从 GitHub 一键安装（详见 README「一键安装」）：

```bash
# macOS / Linux 单行
git clone https://github.com/wjxutopia/video-downloader-skill.git && python3 video-downloader-skill/scripts/bootstrap_agent_install.py
# Windows PowerShell 单行
git clone https://github.com/wjxutopia/video-downloader-skill.git; if ($?) { python video-downloader-skill\scripts\bootstrap_agent_install.py }
```

> Ubuntu 24.04+/Debian 12+ 系统 Python 受 PEP 668 保护：bootstrap 检测到 `externally-managed-environment` 会自动降级 `--user --break-system-packages`（仅写用户目录），仍失败时按提示改用 venv。

本地已有技能包时：

```bash
# 一键傻瓜式安装（装依赖 + 复制技能到用户技能目录 + 自检）
python "<skill_dir>/scripts/bootstrap_agent_install.py"
# 安装后验收（离线测试 + 真实下载一条 19 秒公开视频）
python "<skill_dir>/scripts/verify.py"
# 中国大陆网络验收 YouTube 需代理（或 --url 换可达视频）
python "<skill_dir>/scripts/verify.py" --proxy http://127.0.0.1:7890
# 环境自检（JSON，ready:true 即就绪）
python "<skill_dir>/scripts/check_env.py"
# 升级解析器
python -m pip install -U yt-dlp yt-dlp-ejs
# 离线单元测试
python "<skill_dir>/tests/test_download_video.py"
```

技能目录默认 `~/.office-raccoon/agent/skills/video-downloader`，可用 `OFFICE_RACCOON_SKILLS_DIR` / `SKILL_INSTALL_DIR` / `--skills-dir` 覆盖；其他 Agent 以其用户技能目录为准。

## 合规

仅下载用户有权下载的内容；遵守目标平台服务条款与版权法。本技能不做 DRM 绕过、不破解付费墙、不主动收集浏览器登录态。
