# Changelog

本文件记录项目的所有重要变更。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，按日期组织（项目跟随 git 提交演进，不设独立版本号）。

## 2026-12-19 — 第二轮全量审计修复

### 修复（Fixed）

- **Windows 中文文件名误报失败**：yt-dlp 子进程强制 UTF-8（`-X utf8`），与父进程解码严格对齐。此前普通中文 Windows（GBK 管道）下中文路径乱码 → 误报 `missing`/下载失败。
- **Python 兼容声明失效**：现行 yt-dlp 要求 Python ≥ 3.11，README 徽章/依赖表、usage.md、CI 矩阵全部同步（原 3.10 声明会导致真实下载 ImportError，而离线 CI 无法发现）。
- **`--cookies-from-browser` 带 PROFILE/KEYRING/CONTAINER 语法在元数据阶段解析失败**：按 yt-dlp CLI 语义拆分 `BROWSER[+KEYRING][:PROFILE][::CONTAINER]`。
- **`probe_file` 校验强度不足**：由仅查时长>0 改为按下载模式校验流构成（视频需 video+audio 齐全；`--audio-only` 需 audio），与文档承诺一致；源本身无音轨会注明。
- **`--list-formats` 对带 list= 的 URL 逐条枚举整个播放列表**：默认补 `--no-playlist`，显式 `--playlist` 才枚举。
- **安装器半安装窗口**：三个安装入口统一为 备份→替换→失败回滚；`install.ps1`/`install.sh` 与 bootstrap 的排除清单对齐（`.git`/`downloads`/`__pycache__`/`*.pyc`），不再把下载产物和 git 历史拷进技能目录。
- **PEP 668 环境安装失败**（Ubuntu 24.04+/Debian 12+）：bootstrap 自动降级 `--user --break-system-packages`（仅写用户目录），仍失败给出 venv 指引。
- **verify.py 超时遗留孤儿进程**：改为杀整棵进程树；`RESULT_JSON` 解析增加容错（`bad_result_json`）。
- **check_env / bootstrap / verify 输出编码统一 UTF-8**，消除 Windows 管道乱码。
- **受管 Node 路径（`BOX_AGENT_NODE`）失效时不再跳过 PATH 中的 node**。

### 新增（Added）

- **URL 加固**：必须 `http(s)://` 开头；yt-dlp 命令以 `--` 分隔 URL，杜绝以 `-` 开头的输入被当作选项（如 `--exec`）执行。
- **旧版 yt-dlp 自动降级**：按能力探测 `--js-runtimes` 支持，不支持时自动跳过该参数并提示升级，不再整体失败。
- **单视频零预解析**：不再做双重完整提取（降低延迟与 429 风险）；标题/解析器从 `after_move` 打印捕获；仅播放列表保留 flat 预解析做 >20 条守卫。
- **RESULT_JSON 契约补全**：播放列表部分失败新增 `failed_entries`；`ok=false` 恒有 `error`/`hint`；成品路径去重。
- **redact 掩码增强**：覆盖 `--flag=value` 等号形式与 URL 内嵌凭据（`user:pass@`），敏感模式扩充（`auth=`/`sig=`/`api_key=` 等）。
- **verify.py `--proxy` 透传**：中国大陆网络可完成 YouTube 端到端验收。
- **确定性错误不再重试**：Unsupported URL / DRM / 私有视频等元数据失败立即终止，不空耗 3 次请求。
- **JS 运行时探测补 quickjs**（优先级 deno > node > quickjs > bun，与上游一致）。
- **离线单元测试 25 → 54 项**：新增主流程 RESULT_JSON 契约（成功/跳过/缺失/部分失败/守卫/不重试）、probe 流校验、URL 加固、cookies 规格拆分、JS 能力探测、redact 增强等用例。
- **CI 强化**：Python 矩阵 3.11/3.13/3.14；新增 yt-dlp 安装 + import 冒烟步骤（可捕获 Python 版本下限类不兼容）；新增 ruff lint 步骤；官方 actions 升级 checkout@v5 / setup-python@v6（消除 Node 20 弃用警告）。
- **ruff 静态检查**：`ruff.toml` 固定规则集（忽略中文全角标点误报），修复全部风格问题（显式 `check=False`、`contextlib.suppress`、列表解包等）。
- **.gitignore 补充** `cookies*.txt` / `*.netrc` / `.env` / `.venv/`，防止凭据误提交。
- 本 CHANGELOG。

### 变更（Changed）

- 文档：Windows 单行安装命令改 `if ($?)` 防止 clone 失败后继续执行；「重复下载」措辞修正（预合并格式默认跳过、分离流可能覆盖）；SKILL.md 宿主专有工具名改为通用表述并补充 `--extra` 安全边界（禁止透传 `--exec`/`--batch-file` 等执行类参数）。

## 2026-12-18 — 首轮审计修复

- fix: resolve audit findings across CLI, docs and installers（git `1db4259`）。

## 2026-12-18 — 初始发布

- feat: video-downloader Agent Skill（yt-dlp 封装，跨平台，零配置）（git `2f84b88`）。