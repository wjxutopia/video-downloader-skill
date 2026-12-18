#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""video-downloader 核心脚本：基于 yt-dlp 把在线视频下载到本地。

示例:
    python download_video.py "https://www.youtube.com/watch?v=XXXX" -o ./downloads
    python download_video.py URL -q 720
    python download_video.py URL --audio-only --audio-format m4a
    python download_video.py URL --playlist --playlist-items 1:5
    python download_video.py URL --list-formats

stdout 最后一行输出 RESULT_JSON {...}，含 ok / files / 校验结果，供 Agent 解析。
依赖: yt-dlp + yt-dlp-ejs (pip install -U yt-dlp yt-dlp-ejs)；ffmpeg（合并/转码）；
ffprobe（可选，完整性校验）；JS 运行时 deno/node/bun（YouTube 完整解析）。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

FILE_MARK = "VIDEO_FILE:"
AUDIO_FORMATS = ("mp3", "m4a", "opus", "flac", "wav")
SENSITIVE_FLAGS = {
    "--add-header", "--cookies", "--username", "--password", "--video-password",
    "--proxy", "--netrc-file", "--client-certificate", "--client-certificate-key",
}
SECRET_RE = re.compile(r"(?i)(cookie:|authorization:|password=|token=|secret=)")


def emit(obj: dict) -> None:
    print("RESULT_JSON " + json.dumps(obj, ensure_ascii=False), flush=True)


def die(msg: str, hint: str | None = None, **extra) -> None:
    out = {"ok": False, "error": msg}
    if hint:
        out["hint"] = hint
    out.update(extra)
    emit(out)
    sys.exit(1)


def redact(cmd: list[str]) -> str:
    """回显命令时掩码敏感参数，避免 cookies/密码进入日志。"""
    out, hide = [], False
    for a in cmd:
        if hide:
            out.append("***")
            hide = False
            continue
        if a in SENSITIVE_FLAGS:
            out.append(a)
            hide = True
            continue
        out.append("***" if SECRET_RE.search(a) else a)
    return " ".join(out)


def classify_error(text: str) -> str:
    """把 yt-dlp 常见报错映射成可执行建议。"""
    t = text.lower()
    if "drm" in t:
        return "内容受 DRM 保护，无法下载（本技能不绕过 DRM）。"
    if "sign in" in t or "login" in t or "cookies" in t or "account" in t:
        return ("需要登录/年龄/机器人校验：经用户同意后用 --cookies-from-browser chrome"
                "（或 edge/firefox）或 --cookies-file cookies.txt 重试。")
    if "private video" in t:
        return "私有视频，仅所有者可见，无法下载。"
    if "is not a valid url" in t:
        return "链接格式不正确：请提供以 http:// 或 https:// 开头的视频页面链接。"
    if "video unavailable" in t or "has been removed" in t or "not available" in t:
        return "视频不可用/已删除，或受地区限制；可尝试对应地区的代理网络。"
    if "403" in t:
        return "HTTP 403：先升级 yt-dlp（pip install -U yt-dlp）；仍失败可能需要 cookies 或更换网络。"
    if "429" in t:
        return "HTTP 429 被限流：稍后再试，或降低分片并发（--extra -N 1）。"
    if "unsupported url" in t:
        return "链接不受支持或解析器过期：先升级 yt-dlp；确认链接是视频页而非频道/主页。"
    if "getaddrinfo" in t or "name or service not known" in t:
        return "域名无法解析：检查链接拼写；若站点需代理，请配置代理后重试（--extra --proxy ...）。"
    if ("timed out" in t or "connection" in t or "network" in t
            or "unable to download webpage" in t):
        return "网络问题：YouTube 等站点在中国大陆网络需代理；检查代理/VPN 后重试（--extra --proxy ...）。"
    if "ffmpeg" in t:
        return "ffmpeg 缺失或过旧：安装/升级 ffmpeg 并加入 PATH（或设 FFMPEG_DIR 指向其目录）。"
    return "详见输出日志；可尝试升级 yt-dlp、用 --list-formats 查看可用格式，或更换网络/cookies。"


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="基于 yt-dlp 的在线视频本地下载器（video-downloader skill）",
        epilog="注意：--extra 之后的参数会原样传给 yt-dlp，URL 必须放在 --extra 之前。")
    p.add_argument("url", help="视频页面链接（或播放列表链接）")
    p.add_argument("-o", "--outdir", default=None, help="输出目录，默认当前工作目录下的 downloads")
    p.add_argument("-q", "--quality", default="1080",
                   help="best/worst 或高度上限：1080/720/480/360 等，默认 1080")
    p.add_argument("--audio-only", action="store_true", help="只提取音频")
    p.add_argument("--audio-format", default="mp3", choices=AUDIO_FORMATS, help="音频格式（默认 mp3）")
    p.add_argument("--playlist", action="store_true",
                   help="下载整个播放列表（默认只下单视频；指定 --playlist-items 时自动启用）")
    p.add_argument("--playlist-items", default=None, help="播放列表条目，如 1:5 或 1,3,7（隐含 --playlist）")
    p.add_argument("--filename", default=None,
                   help="yt-dlp 输出模板，默认 '%%(title).120B [%%(id)s].%%(ext)s'")
    p.add_argument("--subs", default=None, help="下载字幕并指定语言，如 'zh.*,en'")
    p.add_argument("--auto-subs", action="store_true", help="使用自动生成字幕（需配合 --subs）")
    p.add_argument("--embed-subs", action="store_true", help="把字幕内嵌进视频文件（需配合 --subs，需 ffmpeg）")
    p.add_argument("--cookies-from-browser", default=None,
                   help="从浏览器读取 cookies：chrome/edge/firefox 等（须用户同意）")
    p.add_argument("--cookies-file", default=None, help="Netscape 格式 cookies.txt 路径")
    p.add_argument("--list-formats", action="store_true", help="只列出可用格式，不下载（无需 ffmpeg）")
    p.add_argument("--skip-verify", action="store_true", help="跳过 ffprobe 完整性校验")
    p.add_argument("--extra", nargs=argparse.REMAINDER, default=[],
                   help="其余参数原样透传给 yt-dlp（放最后，URL 放它之前）")
    a = p.parse_args(argv)
    if a.quality not in ("best", "worst"):
        if not a.quality.isdigit() or int(a.quality) <= 0:
            p.error("--quality 只支持 best/worst 或正整数高度（如 1080）")
    if a.playlist_items and not a.playlist:
        a.playlist = True  # 指定了条目范围即隐含播放列表，避免 -I 被静默丢弃
    if (a.embed_subs or a.auto_subs) and not a.subs:
        p.error("--embed-subs / --auto-subs 需配合 --subs 使用，例如 --subs \"zh.*,en\" --embed-subs")
    return a


def find_ffmpeg_location() -> str | None:
    """跨平台定位 ffmpeg：FFMPEG_DIR > PATH > 常见安装位置 > imageio-ffmpeg。

    返回目录或可执行文件路径（yt-dlp --ffmpeg-location 两者皆接受）。
    FFMPEG_DIR 指向目录时会校验其中确有 ffmpeg，避免假阳性。
    """
    name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    env = os.environ.get("FFMPEG_DIR")
    if env:
        p = Path(env)
        if p.is_file():
            return str(p)
        if p.is_dir() and (p / name).is_file():
            return str(p)
    exe = shutil.which("ffmpeg")
    if exe:
        return str(Path(exe).parent)
    candidates = []
    if os.name == "nt":
        for root in (os.environ.get("LOCALAPPDATA"), os.environ.get("ProgramFiles"),
                     os.environ.get("ProgramFiles(x86)"), "C:\\"):
            if root:
                candidates += [Path(root) / "ffmpeg" / "bin", Path(root) / "ffmpeg"]
        candidates += [Path("C:/ffmpeg/bin"), Path("C:/ffmpeg")]
    else:
        candidates += [Path("/usr/local/bin"), Path("/opt/homebrew/bin"),
                       Path("/usr/bin"), Path("/snap/bin")]
    for d in candidates:
        try:
            if (d / name).is_file():
                return str(d)
        except OSError:
            continue
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if Path(exe).is_file():
            return exe
    except Exception:  # noqa: BLE001
        pass
    return None


def find_ffprobe() -> str | None:
    """定位 ffprobe：PATH 优先，其次 ffmpeg 同目录（imageio-ffmpeg 不带 ffprobe）。"""
    p = shutil.which("ffprobe")
    if p:
        return p
    loc = find_ffmpeg_location()
    if loc:
        d = Path(loc) if Path(loc).is_dir() else Path(loc).parent
        cand = d / ("ffprobe.exe" if os.name == "nt" else "ffprobe")
        if cand.is_file():
            return str(cand)
    return None


def js_runtime_args() -> list[str]:
    """YouTube 完整解析需要 JS 运行时（yt-dlp 默认只启用 deno）。

    自动探测可用运行时并启用，优先级 deno > node（含受管 Node）> bun。
    """
    deno = shutil.which("deno")
    if deno:
        return ["--js-runtimes", "deno:" + deno]
    node = os.environ.get("BOX_AGENT_NODE") or shutil.which("node")
    if node and Path(node).is_file():
        return ["--js-runtimes", "node:" + node]
    bun = shutil.which("bun")
    if bun:
        return ["--js-runtimes", "bun:" + bun]
    return []


def build_args(a) -> list[str]:
    """组装 yt-dlp 命令行参数（不含解释器与 -m yt_dlp 前缀）。"""
    outdir = Path(a.outdir).resolve() if a.outdir else (Path.cwd() / "downloads").resolve()
    cmd = [
        "--newline", "--no-colors", "--progress",
        "--socket-timeout", "30",
        "--retries", "5", "--fragment-retries", "5",
        "-N", "4",
        "--no-abort-on-error",
        "-P", str(outdir),
        "-o", a.filename or "%(title).120B [%(id)s].%(ext)s",
        "--print", "after_move:" + FILE_MARK + "%(filepath)s",
    ]
    if os.name == "nt":
        cmd.append("--windows-filenames")  # 仅 Windows 需要；避免在 macOS/Linux 改写合法字符
    ffloc = find_ffmpeg_location()
    if ffloc:
        cmd += ["--ffmpeg-location", ffloc]
    cmd += js_runtime_args()
    if a.cookies_from_browser:
        cmd += ["--cookies-from-browser", a.cookies_from_browser]
    if a.cookies_file:
        cmd += ["--cookies", a.cookies_file]
    if a.list_formats:
        cmd += list(a.extra or [])
        return cmd + ["-F", a.url]
    if a.audio_only:
        cmd += ["-f", "bestaudio/best", "-x", "--audio-format", a.audio_format]
    elif a.quality == "best":
        cmd += ["-f", "bestvideo*+bestaudio/best"]
    elif a.quality == "worst":
        cmd += ["-f", "worstvideo+worstaudio/worst"]
    else:
        h = int(a.quality)
        cmd += ["-f",
                f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/"
                f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best",
                "--merge-output-format", "mp4"]
    if not a.playlist:
        cmd.append("--no-playlist")
    elif a.playlist_items:
        cmd += ["-I", a.playlist_items]
    if a.subs:
        cmd += ["--write-subs", "--sub-langs", a.subs]
        if a.auto_subs:
            cmd.append("--write-auto-subs")
        if a.embed_subs:
            cmd.append("--embed-subs")
    cmd += list(a.extra or [])
    cmd.append(a.url)
    return cmd


def probe_file(path: Path) -> dict:
    """用 ffprobe 校验文件可解码、有时长、含音视频流；缺 ffprobe 时标记 verify_skipped。"""
    ffprobe = find_ffprobe()
    if not ffprobe:
        return {"verified": False, "verify_skipped": True, "verify_note": "ffprobe 缺失，跳过校验"}
    try:
        p = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,codec_name", "-of", "json", str(path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    except Exception as e:  # noqa: BLE001
        return {"verified": False, "verify_note": f"ffprobe 执行失败: {e}"}
    if p.returncode != 0:
        return {"verified": False, "verify_note": (p.stderr or "").strip()[:300]}
    try:
        data = json.loads(p.stdout or "{}")
    except json.JSONDecodeError:
        return {"verified": False, "verify_note": "ffprobe 输出解析失败"}
    try:
        dur = float(data.get("format", {}).get("duration") or 0)
    except (TypeError, ValueError):
        dur = 0.0
    streams = [f"{s.get('codec_type')}:{s.get('codec_name')}" for s in data.get("streams", [])]
    return {"verified": dur > 0, "duration_seconds": round(dur, 2), "streams": streams}


def fetch_meta(a):
    import yt_dlp
    opts = {"quiet": True, "no_warnings": True, "skip_download": True,
            "socket_timeout": 30, "noplaylist": not a.playlist,
            "extract_flat": "in_playlist"}
    if a.playlist_items:
        opts["playlist_items"] = a.playlist_items
    if a.cookies_from_browser:
        opts["cookiesfrombrowser"] = (a.cookies_from_browser,)
    if a.cookies_file:
        opts["cookiefile"] = a.cookies_file
    ffloc = find_ffmpeg_location()
    if ffloc:
        opts["ffmpeg_location"] = ffloc
    js = js_runtime_args()
    if js:
        opts["js_runtimes"] = {js[1].split(":", 1)[0]: {"path": js[1].split(":", 1)[1]}}
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(a.url, download=False)


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    a = parse_args(argv)
    try:
        import yt_dlp  # noqa: F401
    except ImportError:
        die("缺少依赖 yt-dlp", hint=f'先运行: "{sys.executable}" -m pip install -U yt-dlp yt-dlp-ejs')

    if not a.list_formats:
        if not find_ffmpeg_location():
            die("缺少 ffmpeg（合并/转码需要）",
                hint="安装 ffmpeg 并加入 PATH，或设环境变量 FFMPEG_DIR 指向其目录；"
                     "无管理员权限时可 pip install imageio-ffmpeg（自带 ffmpeg）")
    outdir = Path(a.outdir).resolve() if a.outdir else (Path.cwd() / "downloads").resolve()
    if not a.list_formats:
        outdir.mkdir(parents=True, exist_ok=True)

    title, extractor, count = None, None, None
    if not a.list_formats:
        info, last_err = None, None
        for attempt in range(3):
            try:
                info = fetch_meta(a)
                break
            except Exception as e:  # noqa: BLE001
                last_err = e
                if attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
        if info is None:
            if a.playlist:
                die(f"解析视频信息失败: {last_err}", hint=classify_error(str(last_err)))
            # 单视频：元数据失败不阻塞下载，yt-dlp 下载阶段自带重试
            print(f"[video-downloader] 警告：元数据解析失败（{last_err}），直接进入下载阶段", flush=True)
            info = {}
        title = info.get("title")
        extractor = info.get("extractor_key")
        if info.get("_type") == "playlist":
            entries = list(info.get("entries") or [])
            count = len(entries)
            if a.playlist and count > 20 and not a.playlist_items:
                die(f"播放列表共 {count} 个视频，数量过大",
                    hint="请用 --playlist-items 指定范围（如 1:10），或先征得用户同意再全量下载")

    cmd = [sys.executable, "-m", "yt_dlp"] + build_args(a)
    print("[video-downloader] " + redact(cmd), flush=True)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", bufsize=1)
    files, skipped, tail = [], [], deque(maxlen=30)
    for line in proc.stdout:
        line = line.rstrip("\r\n")
        print(line, flush=True)
        if line.startswith(FILE_MARK):
            files.append(line[len(FILE_MARK):])
            continue
        m = re.match(r"^\[download\] (.+) has already been downloaded$", line)
        if m:
            skipped.append(m.group(1))
        else:
            tail.append(line)
    rc = proc.wait()

    if a.list_formats:
        emit({"ok": rc == 0, "mode": "list-formats", "url": a.url,
              "note": "可用格式见上方 -F 输出"})
        return 0 if rc == 0 else 1
    if rc != 0 and not files:
        die(f"yt-dlp 退出码 {rc}", hint=classify_error("\n".join(tail)),
            log_tail=list(tail)[-15:])
    if not files and skipped:
        files = list(dict.fromkeys(skipped))  # 文件已存在被跳过：按成品路径返回
    if not files:
        joined = "\n".join(tail)
        hint = ("目标文件已存在，yt-dlp 跳过下载：加 --extra --force-overwrites 或换一个 -o 输出目录"
                if "already been downloaded" in joined else "未捕获到成品文件，详见日志")
        die("未捕获到成品文件", hint=hint, log_tail=list(tail)[-15:])

    results = []
    for fp in files:
        f = Path(fp)
        if not f.is_file():
            results.append({"path": fp, "missing": True})
            continue
        item = {"path": str(f), "size_bytes": f.stat().st_size}
        if fp in skipped:
            item["skipped"] = True
        if not a.skip_verify:
            item.update(probe_file(f))
        results.append(item)
    ok = rc == 0 and bool(results) and all(not r.get("missing") for r in results)
    out = {"ok": ok, "url": a.url, "title": title, "extractor": extractor,
           "output_dir": str(outdir), "files": results}
    if count is not None:
        out["playlist_entries"] = count
    if any(r.get("skipped") for r in results):
        out["skipped"] = True
    if rc != 0:
        out["partial"] = True
        out["hint"] = classify_error("\n".join(tail))
    emit(out)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
