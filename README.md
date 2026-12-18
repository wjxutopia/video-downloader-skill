<div align="center">

# 🎬 video-downloader

**把视频链接发给 AI Agent，视频直接下载到本地。**
基于 [yt-dlp](https://github.com/yt-dlp/yt-dlp) 的 Agent Skill 封装 · 1000+ 站点 · 跨平台 · 零配置

[![Python](https://img.shields.io/badge/python-3.11%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Powered by yt-dlp](https://img.shields.io/badge/powered%20by-yt--dlp-red?logo=youtube&logoColor=white)](https://github.com/yt-dlp/yt-dlp)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)](#-安装)
[![Tests](https://github.com/wjxutopia/video-downloader-skill/actions/workflows/tests.yml/badge.svg)](https://github.com/wjxutopia/video-downloader-skill/actions/workflows/tests.yml)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)](#-贡献)

[⚡ 一键安装](#-一键安装给-agent-的一句话) · [📦 手动安装](#-手动安装) · [🚀 使用](#-使用) · [🛠 参数](#-参数参考) · [❓ 排错](#-排错) · [🤝 贡献](#-贡献)

</div>

---

## ✨ 为什么选它

> 不用记命令、不用挑格式、不用手动合并音视频。**发一个链接，剩下的交给 Agent。**

- 🌐 **1000+ 站点**：YouTube、Bilibili、优酷、腾讯视频、爱奇艺、抖音、快手、X/Twitter、TikTok、Vimeo、Niconico……yt-dlp 支持的都支持
- 🎯 **智能默认**：单视频 · ≤1080p · 优先 mp4 · ffmpeg 自动合并音视频 · 自动命名
- 🧩 **零配置自适应**：自动定位 ffmpeg（PATH / `FFMPEG_DIR` / 常见安装目录 / `imageio-ffmpeg` 回退），自动启用 JS 运行时（deno→node→quickjs→bun），Windows / macOS / Linux 通吃
- 🎚 **灵活可控**：清晰度上限、纯音频（mp3/m4a/opus/flac/wav）、字幕下载与内嵌、播放列表选段、cookies、代理
- ✅ **下载即校验**：ffprobe 自动验证可解码 / 时长 / 音视频流，输出结构化 `RESULT_JSON`，Agent 可直接判断成败
- 🩺 **失败给方案**：登录 / 403 / 429 / 地区限制 / DRM / 网络问题，自动映射成可执行的下一步建议
- 🛡 **安全克制**：不绕 DRM、不破解付费墙、不主动读浏览器 Cookie；只做用户有权做的下载

## 🎥 效果一览

```text
你：帮我把这个视频下载到本地 https://www.youtube.com/watch?v=jNQXAC9IVRw
Agent：✅ 已下载 Me at the zoo [jNQXAC9IVRw].mp4（19.06s · 521 KB · video:av1 + audio:aac · 校验通过）
       保存到 ./downloads/
```

底层输出（供 Agent 解析）：

```json
{"ok": true, "title": "Me at the zoo", "extractor": "Youtube",
 "files": [{"path": ".../Me at the zoo [jNQXAC9IVRw].mp4", "size_bytes": 533932,
            "duration_seconds": 19.06, "streams": ["video:av1", "audio:aac"], "verified": true}]}
```

---

## ⚡ 一键安装（给 Agent 的一句话）

把下面**整句话**发给你的 AI Agent（小浣熊 / Claude / 任何能跑 shell 的 Agent），它会自动完成安装与验收：

> 请从 GitHub 安装 video-downloader 技能：克隆 https://github.com/wjxutopia/video-downloader-skill ，运行 `python scripts/bootstrap_agent_install.py` 完成一键安装（自动装 yt-dlp、yt-dlp-ejs、必要时 imageio-ffmpeg，并把技能复制到 Agent 用户技能目录），然后运行 `python scripts/verify.py` 做端到端验收并告诉我结果。

等价的**单行 shell**（任何终端可直接粘贴）：

```bash
# macOS / Linux
git clone https://github.com/wjxutopia/video-downloader-skill.git && python3 video-downloader-skill/scripts/bootstrap_agent_install.py
```

```powershell
# Windows PowerShell
git clone https://github.com/wjxutopia/video-downloader-skill.git; if ($?) { python video-downloader-skill\scripts\bootstrap_agent_install.py }
```

没有 git？用压缩包（同样一条命令）：

```bash
# macOS / Linux
curl -L https://github.com/wjxutopia/video-downloader-skill/archive/refs/heads/main.zip -o vd.zip && unzip -q vd.zip && python3 video-downloader-skill-main/scripts/bootstrap_agent_install.py
```

```powershell
# Windows PowerShell
iwr https://github.com/wjxutopia/video-downloader-skill/archive/refs/heads/main.zip -OutFile vd.zip; if ($?) { Expand-Archive vd.zip -Force; python video-downloader-skill-main\scripts\bootstrap_agent_install.py }
```

`bootstrap_agent_install.py` 会自动：① `pip install -U yt-dlp yt-dlp-ejs`；② 找不到 ffmpeg 时补装 `imageio-ffmpeg`；③ 复制技能到用户技能目录（`OFFICE_RACCOON_SKILLS_DIR` / `SKILL_INSTALL_DIR` / `--skills-dir` 可覆盖）；④ 运行环境自检。**无需管理员权限、无需改 PATH。**

---

## 📦 手动安装

只想自己装？每个平台三条命令搞定。

### macOS

```bash
brew install python ffmpeg node                 # 1. 运行时（node 供 YouTube 完整解析）
python3 -m pip install -U yt-dlp yt-dlp-ejs      # 2. 下载引擎
git clone https://github.com/wjxutopia/video-downloader-skill.git \
  && python3 video-downloader-skill/scripts/bootstrap_agent_install.py --skip-deps   # 3. 装技能
```

### Windows

```powershell
winget install -e --id Python.Python.3.12                  # 1. 运行时
winget install -e --id Gyan.FFmpeg
winget install -e --id OpenJS.NodeJS
python -m pip install -U yt-dlp yt-dlp-ejs                 # 2. 下载引擎
git clone https://github.com/wjxutopia/video-downloader-skill.git; if ($?) { python video-downloader-skill\scripts\bootstrap_agent_install.py --skip-deps }   # 3. 装技能
```

### Linux (Debian/Ubuntu)

```bash
sudo apt install python3 python3-pip ffmpeg nodejs
python3 -m pip install -U yt-dlp yt-dlp-ejs
git clone https://github.com/wjxutopia/video-downloader-skill.git && python3 video-downloader-skill/scripts/bootstrap_agent_install.py --skip-deps
```

> 💡 Ubuntu 24.04+/Debian 12+ 的系统 Python 受 PEP 668 保护，直接 pip 会报 `externally-managed-environment`：bootstrap 会自动降级 `--user --break-system-packages` 重试（只写用户目录）；仍失败时按提示改用 venv。

> 💡 不想装系统 ffmpeg？`python -m pip install imageio-ffmpeg` 即可，脚本会自动识别其自带 ffmpeg（免管理员）。
> 💡 技能目录默认 `~/.office-raccoon/agent/skills/`；其他 Agent 请用 `--skills-dir` 指向它的用户技能目录。

### 依赖清单

| 依赖 | 用途 | 必需性 | 获取 |
|---|---|---|---|
| Python ≥ 3.11 | 运行脚本（现行 yt-dlp 要求 ≥ 3.11） | 必需 | 系统包 / python.org / Agent 受管解释器 |
| yt-dlp | 解析与下载 | 必需 | `pip install -U yt-dlp` |
| yt-dlp-ejs | YouTube n-challenge 本地求解器 | YouTube 推荐 | `pip install -U yt-dlp-ejs` |
| ffmpeg | 合并音视频 / 转码 / 内嵌字幕 | 必需（三选一） | 系统安装 / `FFMPEG_DIR` / `pip install imageio-ffmpeg` |
| ffprobe | 下载后完整性校验 | 可选 | 随 ffmpeg 附带；缺失仅跳过校验（验收不判失败） |
| JS 运行时 (deno/node/quickjs/bun) | YouTube 完整解析 | YouTube 必需 | 自动探测；建议 `brew/winget install node` |

---

## 🚀 使用

装好后**直接对 Agent 说**：

> 帮我把这个视频下载到本地：`<链接>`

更多说法：

- 「下载这个视频，只要 720p」→ `-q 720`
- 「把这个视频转成 mp3」→ `--audio-only --audio-format mp3`
- 「下载这个合集的前 5 个」→ `--playlist --playlist-items 1:5`
- 「带上中文字幕」→ `--subs "zh.*,en" --embed-subs`
- 「这个视频有哪些清晰度？」→ `--list-formats`

命令行手动调用：

```bash
python scripts/download_video.py "https://www.bilibili.com/video/BVxxxx" -o ./downloads
python scripts/download_video.py URL -q 720
python scripts/download_video.py URL --audio-only --audio-format m4a
python scripts/download_video.py URL --playlist --playlist-items 1:5
python scripts/download_video.py URL --subs "zh.*,en" --embed-subs
python scripts/download_video.py URL --list-formats
python scripts/download_video.py URL --extra --proxy http://127.0.0.1:7890
```

## 🛠 参数参考

| 参数 | 说明 | 默认 |
|---|---|---|
| `url` | 视频页 / 播放列表链接 | 必填 |
| `-o, --outdir` | 输出目录 | `./downloads` |
| `-q, --quality` | `best` / `worst` / 高度上限 (1080/720/480…) | `1080` |
| `--audio-only` | 只提取音频 | 关 |
| `--audio-format` | mp3/m4a/opus/flac/wav | mp3 |
| `--playlist` | 下载整个播放列表 | 关（单视频） |
| `--playlist-items` | 条目范围 `1:5` / `1,3,7`（隐含 `--playlist`） | 无 |
| `--filename` | yt-dlp 输出模板 | `%(title).120B [%(id)s].%(ext)s` |
| `--subs` / `--auto-subs` / `--embed-subs` | 字幕语言 / 自动字幕 / 内嵌（后两者需配合 `--subs`） | 无 |
| `--cookies-from-browser` / `--cookies-file` | 浏览器 cookies / cookies.txt（须用户同意） | 无 |
| `--list-formats` | 只列格式不下载 | 关 |
| `--skip-verify` | 跳过 ffprobe 校验 | 关 |
| `--extra ...` | 其余参数透传 yt-dlp（放最后） | 无 |

固定策略：实时进度（`--progress`，下载中可见 %/ETA）· 30s 网络超时 · 重试 5 次 · 分片并发 4 · Windows 兼容文件名（仅 Windows）· 播放列表单项失败不中断 · `after_move` 精确定位成品 · 子进程强制 UTF-8（中文文件名不乱码）· URL 校验 + `--` 分隔（防选项注入）· 敏感参数（cookies/密码/代理）回显掩码。同一输出目录请串行下载，避免同名 `.part` 竞争。

## 🧠 工作原理

```
链接 → (仅播放列表) fetch_meta flat 解析 + >20 条守卫
     → build_args(清晰度/音频/字幕/cookies/ffmpeg/JS 运行时)
     → yt-dlp CLI 子进程(强制 UTF-8 · 实时进度)
     → 捕获 after_move 成品路径/标题/解析器
     → ffprobe 校验(时长/流构成)
     → RESULT_JSON(ok/files/verified/hint)
```

单视频不做预解析（避免双重完整提取，降低延迟与限流风险）；自检与下载共用同一套 ffmpeg / JS 运行时探测逻辑（`check_env.py` 复用 `download_video.py`），保证「自检说行 = 实际能下」。

## ❓ 排错

| 症状 | 处理 |
|---|---|
| `Sign in to confirm…` / 需登录 | 经用户同意 `--cookies-from-browser chrome`（或 edge/firefox）/ `--cookies-file` |
| HTTP 403 | 先 `pip install -U yt-dlp`；仍失败考虑 cookies / 换网络 |
| HTTP 429 | 限流：稍后重试；`--extra -N 1` 降并发 |
| `Video unavailable` / 地区限制 | 换对应地区代理；`--extra --proxy ...` |
| `Unsupported URL` | 升级 yt-dlp；确认是视频页而非频道/主页 |
| `ffmpeg not found` | 装 ffmpeg 加 PATH / 设 `FFMPEG_DIR` / `pip install imageio-ffmpeg` |
| 连接超时（YouTube/X） | 中国大陆需自备代理/VPN |
| DRM 保护 | 无法下载，明确告知，不绕过 |
| 重复下载同一文件 | 预合并格式默认跳过已存在文件；分离流可能重下并覆盖成品。`--extra --no-overwrites` 尽量避免覆盖（`RESULT_JSON` 可能带 `skipped:true`） |
| YouTube 缺格式 | 装 JS 运行时（node/deno）+ `yt-dlp-ejs` |
| `ImportError: Only Python 3.11+` | 现行 yt-dlp 要求 Python ≥ 3.11：升级 Python 或改用 Agent 受管解释器 |

## 🗂 项目结构

```
video-downloader-skill/
├── SKILL.md                       # Agent 技能指令（触发/步骤/边界）
├── scripts/
│   ├── download_video.py          # 核心下载器
│   ├── check_env.py               # 环境自检（与下载共用探测逻辑）
│   ├── bootstrap_agent_install.py # 一键安装
│   └── verify.py                  # 端到端验收（离线测试+真实下载）
├── references/usage.md            # 参数/错误/平台注意
├── tests/test_download_video.py   # 离线单元测试（不联网）
├── install.ps1 / install.sh       # 仅复制技能
├── CHANGELOG.md                   # 变更记录
├── ruff.toml                      # lint 规则（本地与 CI 一致）
├── LICENSE / LICENSE-NOTICE.md
└── README.md
```

## 🧪 测试与验收

```bash
python tests/test_download_video.py   # 离线单元测试（不联网）
python scripts/check_env.py           # 环境自检 ready:true
python scripts/verify.py              # 真实下载一条 19s 公开视频做端到端验收（无 ffprobe 时自动跳过校验）
python scripts/verify.py --proxy http://127.0.0.1:7890   # 中国大陆网络验收 YouTube 需代理；或 --url 换可达视频
```

## 🛡 安全与法律

仅下载你**有权下载**的内容；遵守目标平台服务条款与适用版权法。本技能**不**绕过 DRM、**不**破解付费墙、**不**主动收集浏览器登录态；cookies 仅在用户明确同意后使用。下载内容的使用责任由用户承担。

## 🤝 贡献

欢迎 Issue / PR！流程：Fork → 新建分支 → 改动 + 补测试 → `python tests/test_download_video.py` 全绿 → 提 PR。请保持跨平台兼容与「失败给可执行建议」的风格；重要改动请同步 [CHANGELOG.md](CHANGELOG.md)。

## 📄 许可

- 本技能封装代码：[MIT](LICENSE)
- 上游 [yt-dlp](https://github.com/yt-dlp/yt-dlp)：The Unlicense（详见 [LICENSE-NOTICE.md](LICENSE-NOTICE.md)）

## 🙏 致谢

站在 [yt-dlp](https://github.com/yt-dlp/yt-dlp) 与 [yt-dlp-ejs](https://github.com/yt-dlp/ejs) 的肩膀上。感谢所有维护者与贡献者。

<div align="center">

**如果它帮你省下了时间，欢迎点一个 ⭐ Star！**

</div>
