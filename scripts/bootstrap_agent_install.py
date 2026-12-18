#!/usr/bin/env python3
"""video-downloader 一键安装（通用，跨平台，无需管理员权限）。

自动完成：
  1. 用当前解释器安装/升级 yt-dlp + yt-dlp-ejs（PEP 668 环境自动降级 --user）；
  2. 找不到 ffmpeg 时补装 imageio-ffmpeg（自带 ffmpeg）；
  3. 把本技能复制到 Agent 用户技能目录（OFFICE_RACCOON_SKILLS_DIR /
     SKILL_INSTALL_DIR / --skills-dir 可覆盖，默认 ~/.office-raccoon/agent/skills），
     采用 备份→替换→失败回滚，避免半安装；
  4. 运行环境自检并打印结果。

用法：python bootstrap_agent_install.py [--skills-dir DIR] [--skip-deps]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_SRC = HERE.parent  # 本脚本位于 <skill>/scripts/ 下

_spec = importlib.util.spec_from_file_location("download_video", HERE / "download_video.py")
dv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dv)


def run(cmd: list[str]) -> int:
    print("[bootstrap] " + " ".join(cmd), flush=True)
    return subprocess.call(cmd)


def pip_install(pkgs: list[str]) -> int:
    """pip 安装；externally-managed（PEP 668）时降级 --user --break-system-packages。

    --user 只写用户目录（~/.local），不改动系统包；仍失败则给出 venv 指引。
    """
    base = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-U", *pkgs]
    print("[bootstrap] " + " ".join(base), flush=True)
    p = subprocess.run(base, check=False, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.stdout:
        print(p.stdout, end="", flush=True)
    if p.stderr:
        print(p.stderr, end="", file=sys.stderr, flush=True)
    if p.returncode != 0 and "externally-managed-environment" in ((p.stderr or "") + (p.stdout or "")):
        print("[bootstrap] 检测到 PEP 668 externally-managed 环境；"
              "改用 --user --break-system-packages 重试（仅安装到用户目录，不动系统包）…", flush=True)
        cmd = [*base, "--user", "--break-system-packages"]
        print("[bootstrap] " + " ".join(cmd), flush=True)
        p = subprocess.run(cmd, check=False, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.stdout:
            print(p.stdout, end="", flush=True)
        if p.stderr:
            print(p.stderr, end="", file=sys.stderr, flush=True)
        if p.returncode != 0:
            print("[bootstrap] 仍失败。建议改用虚拟环境：python3 -m venv ~/.venvs/vd && "
                  "~/.venvs/vd/bin/pip install -U " + " ".join(pkgs)
                  + "，之后用该 venv 的解释器运行本技能脚本", file=sys.stderr, flush=True)
    return p.returncode


def install_skill(skills_dir: Path) -> Path:
    """备份→替换→失败回滚 的技能安装；排除 .git/downloads/__pycache__/*.pyc。"""
    dest = skills_dir / "video-downloader"
    if dest.resolve() == SKILL_SRC.resolve():
        print(f"[bootstrap] 源即目标（{dest}），跳过复制", flush=True)
        return dest
    tmp = skills_dir / ".video-downloader.tmp"
    bak = skills_dir / ".video-downloader.bak"
    if tmp.exists():
        shutil.rmtree(tmp)
    if bak.exists():
        shutil.rmtree(bak)
    shutil.copytree(SKILL_SRC, tmp,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "downloads", ".git"))
    moved_old = dest.exists()
    if moved_old:
        dest.rename(bak)
    try:
        tmp.rename(dest)
    except OSError:
        if moved_old:
            bak.rename(dest)  # 回滚，避免旧版已删新版未就位
        raise
    if moved_old:
        shutil.rmtree(bak)
    print(f"[bootstrap] 已安装技能: {dest}", flush=True)
    return dest


def main() -> int:
    dv.setup_stdio()
    p = argparse.ArgumentParser(description="video-downloader 一键安装")
    p.add_argument("--skills-dir", default=None, help="Agent 用户技能目录（默认自动探测）")
    p.add_argument("--skip-deps", action="store_true", help="跳过 pip 依赖安装")
    a = p.parse_args()

    if not (SKILL_SRC / "SKILL.md").is_file():
        print("[bootstrap] 错误：脚本应位于 <skill>/scripts/ 下，未找到上级 SKILL.md", file=sys.stderr)
        return 1

    if not a.skip_deps:
        rc = pip_install(["yt-dlp", "yt-dlp-ejs"])
        if rc != 0:
            print("[bootstrap] yt-dlp 安装失败，请检查网络/pip 后重试", file=sys.stderr)
            return rc
        if not dv.find_ffmpeg_location():
            print("[bootstrap] 未找到 ffmpeg，补装 imageio-ffmpeg（自带 ffmpeg）…", flush=True)
            rc = pip_install(["imageio-ffmpeg"])
            if rc != 0:
                print("[bootstrap] 警告：imageio-ffmpeg 安装失败；请手动安装 ffmpeg 或设 FFMPEG_DIR",
                      file=sys.stderr)

    skills_dir = Path(a.skills_dir or os.environ.get("OFFICE_RACCOON_SKILLS_DIR")
                      or os.environ.get("SKILL_INSTALL_DIR")
                      or (Path.home() / ".office-raccoon" / "agent" / "skills"))
    skills_dir.mkdir(parents=True, exist_ok=True)
    try:
        dest = install_skill(skills_dir)
    except OSError as e:
        print(f"[bootstrap] 技能安装失败（已回滚到旧版本）: {e}", file=sys.stderr)
        return 1

    rc = run([sys.executable, str(dest / "scripts" / "check_env.py")])
    result = {"installed_to": str(dest), "check_env_exit": rc,
              "next": "新会话中发送视频链接即可下载；验收可运行 scripts/verify.py"}
    print("BOOTSTRAP_JSON " + json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())