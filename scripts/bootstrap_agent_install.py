#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""video-downloader 一键安装（通用，跨平台，无需管理员权限）。

自动完成：
  1. 用当前解释器安装/升级 yt-dlp + yt-dlp-ejs；
  2. 找不到 ffmpeg 时补装 imageio-ffmpeg（自带 ffmpeg）；
  3. 把本技能复制到 Agent 用户技能目录（OFFICE_RACCOON_SKILLS_DIR /
     SKILL_INSTALL_DIR / --skills-dir 可覆盖，默认 ~/.office-raccoon/agent/skills）；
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


def main() -> int:
    p = argparse.ArgumentParser(description="video-downloader 一键安装")
    p.add_argument("--skills-dir", default=None, help="Agent 用户技能目录（默认自动探测）")
    p.add_argument("--skip-deps", action="store_true", help="跳过 pip 依赖安装")
    a = p.parse_args()

    if not (SKILL_SRC / "SKILL.md").is_file():
        print("[bootstrap] 错误：脚本应位于 <skill>/scripts/ 下，未找到上级 SKILL.md", file=sys.stderr)
        return 1

    if not a.skip_deps:
        rc = run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-U",
                  "yt-dlp", "yt-dlp-ejs"])
        if rc != 0:
            print("[bootstrap] yt-dlp 安装失败，请检查网络/pip 后重试", file=sys.stderr)
            return rc
        if not dv.find_ffmpeg_location():
            print("[bootstrap] 未找到 ffmpeg，补装 imageio-ffmpeg（自带 ffmpeg）…", flush=True)
            rc = run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                      "imageio-ffmpeg"])
            if rc != 0:
                print("[bootstrap] 警告：imageio-ffmpeg 安装失败；请手动安装 ffmpeg 或设 FFMPEG_DIR",
                      file=sys.stderr)

    skills_dir = Path(a.skills_dir or os.environ.get("OFFICE_RACCOON_SKILLS_DIR")
                      or os.environ.get("SKILL_INSTALL_DIR")
                      or (Path.home() / ".office-raccoon" / "agent" / "skills"))
    skills_dir.mkdir(parents=True, exist_ok=True)
    dest = skills_dir / "video-downloader"
    if dest.resolve() == SKILL_SRC.resolve():
        print(f"[bootstrap] 源即目标（{dest}），跳过复制", flush=True)
    else:
        tmp = skills_dir / ".video-downloader.tmp"
        if tmp.exists():
            shutil.rmtree(tmp)
        shutil.copytree(SKILL_SRC, tmp,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "downloads", ".git"))
        if dest.exists():
            shutil.rmtree(dest)
        tmp.rename(dest)  # 先复制到临时目录再替换，避免半安装
        print(f"[bootstrap] 已安装技能: {dest}", flush=True)

    rc = run([sys.executable, str(dest / "scripts" / "check_env.py")])
    result = {"installed_to": str(dest), "check_env_exit": rc,
              "next": "新会话中发送视频链接即可下载；验收可运行 scripts/verify.py"}
    print("BOOTSTRAP_JSON " + json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
