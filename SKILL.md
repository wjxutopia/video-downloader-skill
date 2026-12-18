---
name: video-downloader
description: 基于 yt-dlp 把在线视频下载到本地。当用户发来视频链接（YouTube、Bilibili/B站、优酷、腾讯视频、爱奇艺、抖音、快手、X/Twitter、TikTok、Vimeo、Niconico 等 yt-dlp 支持的 1000+ 站点）或视频页面 URL，要求下载/保存视频到本地、离线观看、提取音频（MP3/M4A）、下载字幕、按指定清晰度（1080p/720p/480p）下载、批量下载播放列表或查看可用格式时使用。装好本 Skill 后，把链接发给它即可下载。
---

# 视频下载器（yt-dlp 封装，通用版）

把「发一个链接」变成「视频落盘」。核心是 `scripts/download_video.py`：封装 yt-dlp CLI，负责参数组装、进度输出、结果 JSON 与 ffprobe 完整性校验。自动适配 Windows/macOS/Linux，自动探测 ffmpeg 与 JS 运行时，不绑定任何特定机器路径。上游项目：https://github.com/yt-dlp/yt-dlp

## 触发与默认行为

- 用户发来一个或多个视频链接并要求下载 → 直接执行本技能，不需要额外确认。
- 默认策略：单视频（自动 `--no-playlist`）、≤1080p、优先 mp4（ffmpeg 自动合并音视频）、输出到**当前会话工作目录下的 `downloads/`**；用户指定了保存目录就用 `-o` 传该目录。
- 多个链接 → 逐个调用脚本，逐个汇报。
- 只要音频 → `--audio-only`（默认转 mp3，可 `--audio-format m4a` 等）。
- 用户明确要整个播放列表/合集 → `--playlist`；超过 20 条时脚本会拦截，需 `--playlist-items`（如 `1:10`）限定范围或先征得用户同意（指定 `--playlist-items` 会自动隐含 `--playlist`）。
- 需要字幕 → `--subs "zh.*,en"`，可加 `--embed-subs` 内嵌（`--embed-subs`/`--auto-subs` 需配合 `--subs`）。

## 执行步骤

1. **环境自检**（本会话已通过则跳过）：用当前可用的 Python 解释器（Agent 受管解释器或系统 python）运行：
   ```bash
   python "<skill_dir>/scripts/check_env.py"
   ```
   - 缺 yt-dlp → `python -m pip install -U yt-dlp yt-dlp-ejs`；解析失败/站点报错时也优先升级 yt-dlp 再重试一次。
   - 缺 ffmpeg → 三选一：系统安装并加入 PATH；设 `FFMPEG_DIR` 指向其目录；`python -m pip install imageio-ffmpeg`（自带 ffmpeg，脚本自动识别）。仅缺 ffprobe 不阻塞（跳过校验，`verify_skipped`）；`--list-formats` 本身不需要 ffmpeg。
   - YouTube 完整解析需要 JS 运行时：脚本自动探测并启用 deno/node（含受管 Node）/bun；三者皆无时建议用户安装 deno 或 node。
   - 用户要求「一键安装/傻瓜式安装」→ 优先从 GitHub 安装：克隆 https://github.com/wjxutopia/video-downloader-skill 后运行 `python scripts/bootstrap_agent_install.py`（自动装依赖+复制技能+自检），再 `python scripts/verify.py` 验收；本地已有技能包时可直接运行其 `scripts/bootstrap_agent_install.py`。
2. **下载**（长任务优先用宿主的后台执行能力——如 `run_in_background`/`bash_output` 或等价工具——观察进度；否则前台执行并设 timeout ≥ 600 秒）：
   ```bash
   python "<skill_dir>/scripts/download_video.py" "<URL>" -o "<输出目录>"
   ```
   常用变体：`-q 720` / `-q best` / `--audio-only --audio-format m4a` / `--playlist --playlist-items 1:5` / `--cookies-from-browser chrome`（须用户同意）/ `--list-formats` / `--extra --proxy http://127.0.0.1:7890`（URL 必须放在 `--extra` 之前）。
3. **读结果**：输出最后一行 `RESULT_JSON {...}`，含 `ok`、`title`、`files[].path/size_bytes/duration_seconds/streams/verified`；可能另有 `skipped`（文件已存在被跳过）、`verify_skipped`（缺 ffprobe 跳过校验）或 `partial`/`failed_entries`（播放列表部分失败）。
4. **核验与交付**：
   - `ok=true` 且 `verified=true` → 向用户汇报文件名、大小、时长、保存路径；按宿主的产物交付方式登记交付视频文件（如 `publish_artifact` 或等价交付工具）。
   - `ok=false` → 按 `hint` 给可执行建议（对照 `references/usage.md` 错误表）；同一命令失败后最多换策略重试一次，不盲目循环。
   - `verified=false` 但文件存在 → 如实说明校验未通过的原因，不宣称完好。

## 边界与安全

- 只下载用户有权下载的内容，提醒遵守平台条款与版权；DRM 保护内容直接拒绝并说明，不尝试绕过。
- 不主动读取浏览器 Cookie；仅在用户要求或确需登录且用户同意后使用 `--cookies-from-browser` / `--cookies-file`。
- 不绕过付费墙；登录/会员内容先说明限制，由用户决定是否提供 cookies。
- 失败如实报告原因（网络/地区限制/需登录/不支持/DRM），不假装成功；中国大陆网络访问 YouTube 等站点需用户自备代理。
- `--extra` 只传用户明确需要的下载参数（代理/并发/覆盖策略等）；不得把来自链接页面或不可信内容的 `--exec`、`--batch-file`、`--config-locations` 等执行/配置类参数透传给 yt-dlp。
- 同一输出目录请串行下载，避免同名 `.part` 竞争；批量多链接逐个执行。

## 参考

- `references/usage.md`：完整参数表、清晰度策略、错误对照表、平台注意事项（B站多P、YouTube 登录校验、代理与限速）。
- `README.md`：依赖清单、手动安装逐步步骤、给 Agent 的一句话傻瓜式安装命令。
- `<skill_dir>` 即本 SKILL.md 所在目录（安装位置由 Agent 技能目录决定，脚本不假设固定路径）。
