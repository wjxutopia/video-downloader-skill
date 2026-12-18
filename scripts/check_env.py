#!/usr/bin/env python3
"""video-downloader 环境自检：检查 yt-dlp / yt-dlp-ejs / ffmpeg / ffprobe / JS 运行时。

退出码 0 = 可下载（yt-dlp + ffmpeg 就绪）；1 = 缺关键依赖。
ffprobe 缺失只影响完整性校验，不阻塞下载。
检测逻辑与 download_video.py 共用，保证自检结论与实际下载行为一致。
"""
import importlib.util
import json
import pathlib
import subprocess
import sys

_spec = importlib.util.spec_from_file_location(
    "download_video", pathlib.Path(__file__).resolve().parent / "download_video.py")
dv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dv)


def main() -> int:
    dv.setup_stdio()
    res = {"python": sys.version.split()[0], "python_executable": sys.executable}
    try:
        import yt_dlp
        res["yt_dlp"] = yt_dlp.version.__version__
    except ImportError:
        res["yt_dlp"] = None
        res["install_hint"] = f'"{sys.executable}" -m pip install -U yt-dlp yt-dlp-ejs'
    if res.get("yt_dlp"):
        res["yt_dlp_js_flags"] = dv.ytdlp_supports_js_flags()
        if not res["yt_dlp_js_flags"]:
            res["yt_dlp_note"] = ("yt-dlp 版本过旧：不支持 --js-runtimes（下载时会自动降级），"
                                  "YouTube 可能缺格式；建议 pip install -U yt-dlp yt-dlp-ejs")
    try:
        import importlib.metadata as _md
        res["yt_dlp_ejs"] = _md.version("yt-dlp-ejs")
    except Exception:
        res["yt_dlp_ejs"] = None
        res["ejs_note"] = "缺 yt-dlp-ejs：YouTube 可能缺部分格式；pip install yt-dlp-ejs"

    ffloc = dv.find_ffmpeg_location()
    res["ffmpeg_location"] = ffloc
    if ffloc:
        exe = pathlib.Path(ffloc)
        if exe.is_dir():
            exe = exe / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
        try:
            out = subprocess.run([str(exe), "-version"], check=False, capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=20)
            res["ffmpeg_version"] = (out.stdout or "").splitlines()[0]
        except Exception as e:
            res["ffmpeg_version_error"] = str(e)
    res["ffprobe"] = dv.find_ffprobe()
    if not res["ffprobe"]:
        res["note"] = "ffprobe 缺失：下载仍可用，但跳过完整性校验"

    js = dv.js_runtime_args()
    res["js_runtime"] = ({"name": js[1].split(":", 1)[0], "path": js[1].split(":", 1)[1]}
                         if js else None)
    if not js:
        res["js_note"] = "未找到 deno/node/bun：YouTube 解析可能缺格式，建议安装其一"

    res["ready"] = bool(res.get("yt_dlp") and ffloc
                        and res.get("ffmpeg_version") and not res.get("ffmpeg_version_error"))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
