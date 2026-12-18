#!/usr/bin/env python3
"""video-downloader 安装后验收：离线单元测试 + 真实下载一条公开短视频。

用法：python verify.py [--outdir DIR] [--url URL] [--proxy URL] [--offline-only]
默认下载 YouTube 首条公开视频「Me at the zoo」（19 秒公开测试素材）。
中国大陆网络验收 YouTube 需 --proxy http://127.0.0.1:7890（或换 --url 为可达视频）。
退出码 0 = 全部通过。
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
DEFAULT_URL = "https://www.youtube.com/watch?v=jNQXAC9IVRw"


def _kill_tree(proc: subprocess.Popen) -> None:
    """超时后杀整棵进程树，避免 yt-dlp 孙进程成孤儿继续写盘。"""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], check=False, capture_output=True)
        else:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception:
        with contextlib.suppress(Exception):
            proc.kill()


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            s.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="video-downloader 验收")
    p.add_argument("--outdir", default=None, help="测试下载输出目录（默认临时目录）")
    p.add_argument("--url", default=DEFAULT_URL, help="验收用视频链接")
    p.add_argument("--proxy", default=None,
                   help="透传给下载步骤的代理，如 http://127.0.0.1:7890（大陆网络验收 YouTube 需要）")
    p.add_argument("--offline-only", action="store_true", help="只跑离线单元测试")
    a = p.parse_args()

    print("== 1/3 环境自检 ==", flush=True)
    env = subprocess.run([sys.executable, str(HERE / "check_env.py")],
                         check=False, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(env.stdout)
    env_ok = env.returncode == 0

    print("== 2/3 离线单元测试 ==", flush=True)
    tests = subprocess.run([sys.executable, str(SKILL / "tests" / "test_download_video.py")],
                           check=False, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(tests.stderr or tests.stdout)
    tests_ok = tests.returncode == 0

    dl_ok, dl_info, dl_reason = None, None, None
    if not a.offline_only:
        print("== 3/3 真实下载验收 ==", flush=True)
        outdir = Path(a.outdir) if a.outdir else Path(tempfile.mkdtemp(prefix="vd-verify-"))
        dl_cmd = [sys.executable, str(HERE / "download_video.py"), a.url, "-o", str(outdir)]
        if a.proxy:
            dl_cmd += ["--extra", "--proxy", a.proxy]
        proc = subprocess.Popen(dl_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace",
                                start_new_session=(os.name != "nt"))
        try:
            stdout, _ = proc.communicate(timeout=600)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            stdout, _ = proc.communicate()
            dl_reason = "timeout(600s)"
        print(stdout[-4000:])
        for line in stdout.splitlines():
            if line.startswith("RESULT_JSON "):
                try:
                    dl_info = json.loads(line[len("RESULT_JSON "):])
                except json.JSONDecodeError:
                    dl_reason = dl_reason or "bad_result_json"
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