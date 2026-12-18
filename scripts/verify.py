#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""video-downloader 安装后验收：离线单元测试 + 真实下载一条公开短视频。

用法：python verify.py [--outdir DIR] [--url URL] [--offline-only]
默认下载 YouTube 首条公开视频「Me at the zoo」（19 秒，公有领域意义上的公开测试素材）。
退出码 0 = 全部通过。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
DEFAULT_URL = "https://www.youtube.com/watch?v=jNQXAC9IVRw"


def main() -> int:
    p = argparse.ArgumentParser(description="video-downloader 验收")
    p.add_argument("--outdir", default=None, help="测试下载输出目录（默认临时目录）")
    p.add_argument("--url", default=DEFAULT_URL, help="验收用视频链接")
    p.add_argument("--offline-only", action="store_true", help="只跑离线单元测试")
    a = p.parse_args()

    print("== 1/3 环境自检 ==", flush=True)
    env = subprocess.run([sys.executable, str(HERE / "check_env.py")],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(env.stdout)
    env_ok = env.returncode == 0

    print("== 2/3 离线单元测试 ==", flush=True)
    tests = subprocess.run([sys.executable, str(SKILL / "tests" / "test_download_video.py")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(tests.stderr or tests.stdout)
    tests_ok = tests.returncode == 0

    dl_ok, dl_info, dl_reason = None, None, None
    if not a.offline_only:
        print("== 3/3 真实下载验收 ==", flush=True)
        outdir = Path(a.outdir) if a.outdir else Path(tempfile.mkdtemp(prefix="vd-verify-"))
        try:
            dl = subprocess.run([sys.executable, str(HERE / "download_video.py"), a.url, "-o", str(outdir)],
                                capture_output=True, text=True, encoding="utf-8", errors="replace",
                                timeout=600)
            stdout, rc = dl.stdout, dl.returncode
        except subprocess.TimeoutExpired as e:
            stdout = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            rc, dl_reason = None, "timeout(600s)"
        print(stdout[-4000:])
        for line in stdout.splitlines():
            if line.startswith("RESULT_JSON "):
                dl_info = json.loads(line[len("RESULT_JSON "):])
        dl_ok = bool(dl_info and dl_info.get("ok")
                     and all(f.get("verified") or f.get("verify_skipped")
                             for f in dl_info.get("files", [])))
        if dl_ok is False and dl_reason is None:
            dl_reason = "download_failed"

    summary = {"env_ready": env_ok, "unit_tests_passed": tests_ok,
               "download_verified": dl_ok, "download_reason": dl_reason, "download": dl_info,
               "overall": env_ok and tests_ok and (dl_ok if not a.offline_only else True)}
    print("VERIFY_JSON " + json.dumps(summary, ensure_ascii=False), flush=True)
    return 0 if summary["overall"] else 1


if __name__ == "__main__":
    sys.exit(main())
