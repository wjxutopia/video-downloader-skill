#!/usr/bin/env python3
"""download_video.py 的离线单元测试（不联网）：参数组装、错误诊断与主流程契约。"""
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import sys
import tempfile
import types
import unittest
from unittest import mock

_spec = importlib.util.spec_from_file_location(
    "download_video", pathlib.Path(__file__).resolve().parents[1] / "scripts" / "download_video.py")
dv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dv)

URL = "https://example.com/watch?v=test"


def args(extra=()):
    return dv.parse_args([URL, *extra])


def flag_value(cmd, flag):
    return cmd[cmd.index(flag) + 1]


class BuildArgsTests(unittest.TestCase):
    def test_default_single_video_1080_mp4(self):
        cmd = dv.build_args(args())
        self.assertIn("--no-playlist", cmd)
        self.assertIn("height<=1080", flag_value(cmd, "-f"))
        self.assertEqual(flag_value(cmd, "--merge-output-format"), "mp4")
        self.assertIn("--progress", cmd)
        if os.name == "nt":
            self.assertIn("--windows-filenames", cmd)
        else:
            self.assertNotIn("--windows-filenames", cmd)
        self.assertTrue(any(x.startswith("after_move:" + dv.FILE_MARK) for x in cmd))
        self.assertEqual(cmd[-1], URL)

    def test_playlist_items_implies_playlist(self):
        a = dv.parse_args([URL, "--playlist-items", "1:3"])
        self.assertTrue(a.playlist)
        cmd = dv.build_args(a)
        self.assertNotIn("--no-playlist", cmd)
        self.assertEqual(flag_value(cmd, "-I"), "1:3")

    def test_list_formats_keeps_extra(self):
        cmd = dv.build_args(args(["--list-formats", "--extra", "--proxy", "http://127.0.0.1:7890"]))
        self.assertIn("-F", cmd)
        self.assertEqual(flag_value(cmd, "--proxy"), "http://127.0.0.1:7890")
        self.assertEqual(cmd[-1], URL)

    def test_embed_subs_requires_subs(self):
        with self.assertRaises(SystemExit):
            dv.parse_args([URL, "--embed-subs"])

    def test_quality_best_and_worst(self):
        self.assertEqual(flag_value(dv.build_args(args(["-q", "best"])), "-f"),
                         "bestvideo*+bestaudio/best")
        self.assertEqual(flag_value(dv.build_args(args(["-q", "worst"])), "-f"),
                         "worstvideo+worstaudio/worst")

    def test_audio_only(self):
        cmd = dv.build_args(args(["--audio-only", "--audio-format", "m4a"]))
        self.assertIn("-x", cmd)
        self.assertEqual(flag_value(cmd, "--audio-format"), "m4a")
        self.assertNotIn("--merge-output-format", cmd)

    def test_playlist_items(self):
        cmd = dv.build_args(args(["--playlist", "--playlist-items", "1:3"]))
        self.assertNotIn("--no-playlist", cmd)
        self.assertEqual(flag_value(cmd, "-I"), "1:3")

    def test_cookies_and_extra_passthrough(self):
        cmd = dv.build_args(args(["--cookies-from-browser", "chrome",
                                  "--extra", "--proxy", "http://127.0.0.1:7890"]))
        self.assertEqual(flag_value(cmd, "--cookies-from-browser"), "chrome")
        self.assertEqual(flag_value(cmd, "--proxy"), "http://127.0.0.1:7890")
        self.assertEqual(cmd[-1], URL)

    def test_subs(self):
        cmd = dv.build_args(args(["--subs", "zh.*,en", "--embed-subs"]))
        self.assertEqual(flag_value(cmd, "--sub-langs"), "zh.*,en")
        self.assertIn("--embed-subs", cmd)

    def test_invalid_quality_rejected(self):
        with self.assertRaises(SystemExit):
            dv.parse_args([URL, "-q", "abc"])

    def test_zero_quality_rejected(self):
        with self.assertRaises(SystemExit):
            dv.parse_args([URL, "-q", "0"])


class FfmpegProbeTests(unittest.TestCase):
    def test_ffprobe_sibling_of_ffmpeg_dir(self):
        with mock.patch.object(dv.shutil, "which", return_value=None), \
             mock.patch.object(dv, "find_ffmpeg_location", return_value="/opt/ffmpeg/bin"), \
             mock.patch.object(dv.Path, "is_dir", return_value=True), \
             mock.patch.object(dv.Path, "is_file", return_value=True):
            got = dv.find_ffprobe()
            self.assertTrue(got.endswith(("ffprobe", "ffprobe.exe")))

    def test_ffprobe_missing_when_no_ffmpeg(self):
        with mock.patch.object(dv.shutil, "which", return_value=None), \
             mock.patch.object(dv, "find_ffmpeg_location", return_value=None):
            self.assertIsNone(dv.find_ffprobe())

    def test_imageio_fallback_returns_exe_path(self):
        fake_exe = "/fake/ffmpeg-win-x64.exe"
        fake = mock.MagicMock()
        fake.get_ffmpeg_exe.return_value = fake_exe
        with mock.patch.object(dv.shutil, "which", return_value=None), \
             mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(dv.Path, "is_file",
                               lambda self: str(self) == str(dv.Path(fake_exe))), \
             mock.patch.dict(sys.modules, {"imageio_ffmpeg": fake}):
            self.assertEqual(dv.find_ffmpeg_location(), fake_exe)


class ErrorHintTests(unittest.TestCase):
    def test_login(self):
        self.assertIn("cookies", dv.classify_error("ERROR: Sign in to confirm your age"))

    def test_403(self):
        self.assertIn("403", dv.classify_error("HTTP Error 403: Forbidden"))

    def test_unsupported(self):
        self.assertIn("升级", dv.classify_error("ERROR: Unsupported URL: https://x.y"))

    def test_network(self):
        self.assertIn("代理", dv.classify_error("Unable to download webpage: timed out"))

    def test_drm(self):
        self.assertIn("DRM", dv.classify_error("This video is DRM protected"))

    def test_invalid_url(self):
        self.assertIn("http", dv.classify_error("ERROR: 'hello' is not a valid URL"))


class RedactTests(unittest.TestCase):
    def test_masks_cookie_password_proxy(self):
        cmd = ["python", "-m", "yt_dlp", "--add-header", "Cookie: SID=TOPSECRET123",
               "--password", "p@ss", "--proxy", "http://u:p@127.0.0.1:7890", "URL"]
        s = dv.redact(cmd)
        self.assertNotIn("TOPSECRET123", s)
        self.assertNotIn("p@ss", s)
        self.assertNotIn("u:p@", s)


class JsRuntimeTests(unittest.TestCase):
    def test_deno_priority(self):
        with mock.patch.object(dv.shutil, "which", side_effect=lambda n: "/usr/bin/deno" if n == "deno" else None):
            self.assertEqual(dv.js_runtime_args(), ["--js-runtimes", "deno:/usr/bin/deno"])

    def test_managed_node_fallback(self):
        with mock.patch.object(dv.shutil, "which", return_value=None), \
             mock.patch.dict(os.environ, {"BOX_AGENT_NODE": sys.executable}):
            self.assertEqual(dv.js_runtime_args(), ["--js-runtimes", "node:" + sys.executable])

    def test_none_available(self):
        with mock.patch.object(dv.shutil, "which", return_value=None), \
             mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(dv.js_runtime_args(), [])

    def test_build_args_includes_js_runtime(self):
        with mock.patch.object(dv, "js_runtime_args", return_value=["--js-runtimes", "node:/x/node"]):
            cmd = dv.build_args(args())
            self.assertEqual(flag_value(cmd, "--js-runtimes"), "node:/x/node")


class UrlHardeningTests(unittest.TestCase):
    def test_non_http_scheme_rejected(self):
        with self.assertRaises(SystemExit):
            dv.parse_args(["ftp://example.com/v"])

    def test_option_like_url_rejected(self):
        with self.assertRaises(SystemExit):
            dv.parse_args(["--", "--exec=calc.exe"])

    def test_url_separator_present(self):
        cmd = dv.build_args(args())
        self.assertEqual(cmd[-2:], ["--", URL])

    def test_title_and_extractor_prints(self):
        cmd = dv.build_args(args())
        self.assertTrue(any(x.startswith("after_move:" + dv.TITLE_MARK) for x in cmd))
        self.assertTrue(any(x.startswith("after_move:" + dv.EXTRACTOR_MARK) for x in cmd))


class ListFormatsTests(unittest.TestCase):
    def test_default_no_playlist(self):
        self.assertIn("--no-playlist", dv.build_args(args(["--list-formats"])))

    def test_playlist_flag_keeps_playlist(self):
        self.assertNotIn("--no-playlist", dv.build_args(args(["--list-formats", "--playlist"])))


class RedactExtraTests(unittest.TestCase):
    def test_equals_form_masked(self):
        s = dv.redact(["--proxy=http://u:p@127.0.0.1:7890", "--password=abc123"])
        self.assertNotIn("u:p@", s)
        self.assertNotIn("abc123", s)

    def test_url_credentials_masked(self):
        s = dv.redact(["https://user:pass@example.com/video"])
        self.assertNotIn("user:pass@", s)
        self.assertIn("example.com", s)


class JsRuntimeFallbackTests(unittest.TestCase):
    def test_invalid_managed_node_falls_back_to_path(self):
        with mock.patch.object(dv.shutil, "which",
                               side_effect=lambda n: "/usr/bin/node" if n == "node" else None), \
             mock.patch.dict(os.environ, {"BOX_AGENT_NODE": "/nonexistent/node"}):
            self.assertEqual(dv.js_runtime_args(), ["--js-runtimes", "node:/usr/bin/node"])

    def test_quickjs_probe(self):
        with mock.patch.object(dv.shutil, "which",
                               side_effect=lambda n: "/usr/bin/qjs" if n == "qjs" else None), \
             mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(dv.js_runtime_args(), ["--js-runtimes", "quickjs:/usr/bin/qjs"])


class BrowserSpecTests(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(dv.parse_browser_spec("chrome"), ("chrome", None, None, None))

    def test_profile(self):
        self.assertEqual(dv.parse_browser_spec("chrome:Default"), ("chrome", "Default", None, None))

    def test_keyring_and_container(self):
        self.assertEqual(dv.parse_browser_spec("firefox+KWALLET5::Work"),
                         ("firefox", None, "KWALLET5", "Work"))

    def test_profile_and_container(self):
        self.assertEqual(dv.parse_browser_spec("firefox:default::Work"),
                         ("firefox", "default", None, "Work"))

    def test_fetch_meta_uses_split_spec(self):
        fake = mock.MagicMock()
        a = dv.parse_args([URL, "--playlist", "--cookies-from-browser", "chrome:Default"])
        with mock.patch.dict(sys.modules, {"yt_dlp": fake}), \
             mock.patch.object(dv, "find_ffmpeg_location", return_value=None), \
             mock.patch.object(dv, "js_runtime_args", return_value=[]):
            dv.fetch_meta(a)
        opts = fake.YoutubeDL.call_args[0][0]
        self.assertEqual(opts["cookiesfrombrowser"], ("chrome", "Default", None, None))


class ProbeFileTests(unittest.TestCase):
    def _probe(self, payload, audio_only=False):
        fake = types.SimpleNamespace(returncode=0, stdout=json.dumps(payload), stderr="")
        with mock.patch.object(dv, "find_ffprobe", return_value="/usr/bin/ffprobe"), \
             mock.patch.object(dv.subprocess, "run", return_value=fake):
            return dv.probe_file(pathlib.Path("/fake/file.mp4"), audio_only=audio_only)

    def test_video_ok(self):
        r = self._probe({"format": {"duration": "10.0"},
                         "streams": [{"codec_type": "video", "codec_name": "h264"},
                                     {"codec_type": "audio", "codec_name": "aac"}]})
        self.assertTrue(r["verified"])

    def test_missing_audio_fails(self):
        r = self._probe({"format": {"duration": "10.0"},
                         "streams": [{"codec_type": "video", "codec_name": "h264"}]})
        self.assertFalse(r["verified"])
        self.assertIn("audio", r["verify_note"])

    def test_audio_only_ok(self):
        r = self._probe({"format": {"duration": "10.0"},
                         "streams": [{"codec_type": "audio", "codec_name": "mp3"}]}, audio_only=True)
        self.assertTrue(r["verified"])

    def test_zero_duration_fails(self):
        r = self._probe({"format": {"duration": "0"},
                         "streams": [{"codec_type": "video", "codec_name": "h264"},
                                     {"codec_type": "audio", "codec_name": "aac"}]})
        self.assertFalse(r["verified"])


class JsFlagSupportTests(unittest.TestCase):
    def _check(self, has):
        fake_opts = types.SimpleNamespace(create_parser=lambda: types.SimpleNamespace(has_option=lambda o: has))
        with mock.patch.dict(sys.modules, {"yt_dlp": mock.MagicMock(), "yt_dlp.options": fake_opts}):
            return dv.ytdlp_supports_js_flags()

    def test_supported(self):
        self.assertTrue(self._check(True))

    def test_unsupported(self):
        self.assertFalse(self._check(False))

    def test_import_failure(self):
        with mock.patch.dict(sys.modules, {"yt_dlp": None, "yt_dlp.options": None}):
            self.assertFalse(dv.ytdlp_supports_js_flags())


class MainFlowTests(unittest.TestCase):
    """主流程 RESULT_JSON 契约（mock 子进程，不联网）。"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.outdir = pathlib.Path(tmp.name)
        fake_ytdlp = mock.MagicMock()
        fake_ytdlp.version.__version__ = "2026.12.12"
        for p in (
            mock.patch.dict(sys.modules, {"yt_dlp": fake_ytdlp}),
            mock.patch.object(dv, "find_ffmpeg_location", return_value="/fake/ffmpeg"),
            mock.patch.object(dv, "ytdlp_supports_js_flags", return_value=True),
            mock.patch.object(dv, "js_runtime_args", return_value=[]),
            mock.patch.object(dv, "probe_file",
                              return_value={"verified": True, "duration_seconds": 1.0,
                                            "streams": ["video:h264", "audio:aac"]}),
            mock.patch.object(dv, "fetch_meta",
                              side_effect=AssertionError("单视频不应预解析元数据")),
        ):
            p.start()
            self.addCleanup(p.stop)

    def run_main(self, argv, lines, rc=0):
        proc = mock.MagicMock()
        proc.stdout = iter(lines)
        proc.wait.return_value = rc
        buf = io.StringIO()
        with mock.patch.object(dv.subprocess, "Popen", return_value=proc), \
             contextlib.redirect_stdout(buf):
            try:
                code = dv.main(argv)
            except SystemExit as e:
                code = e.code
        result = None
        for line in buf.getvalue().splitlines():
            if line.startswith("RESULT_JSON "):
                result = json.loads(line[len("RESULT_JSON "):])
        return code, result

    def _file(self, name="v.mp4"):
        f = self.outdir / name
        f.write_bytes(b"x" * 16)
        return f

    def test_single_video_ok_with_title(self):
        f = self._file()
        code, r = self.run_main([URL, "-o", str(self.outdir)],
                                ["[download] 100%", f"VIDEO_FILE:{f}",
                                 "VIDEO_TITLE:测试标题", "VIDEO_EXTRACTOR:Generic"])
        self.assertEqual(code, 0)
        self.assertTrue(r["ok"])
        self.assertEqual(r["title"], "测试标题")
        self.assertEqual(r["extractor"], "Generic")
        self.assertTrue(r["files"][0]["verified"])

    def test_skipped_file(self):
        f = self._file()
        code, r = self.run_main([URL, "-o", str(self.outdir)],
                                [f"[download] {f} has already been downloaded"])
        self.assertEqual(code, 0)
        self.assertTrue(r["ok"])
        self.assertTrue(r["skipped"])
        self.assertTrue(r["files"][0]["skipped"])

    def test_missing_file_has_error_and_hint(self):
        code, r = self.run_main([URL, "-o", str(self.outdir)],
                                ["VIDEO_FILE:/nonexistent/x.mp4"])
        self.assertEqual(code, 1)
        self.assertFalse(r["ok"])
        self.assertTrue(r["files"][0]["missing"])
        self.assertIn("error", r)
        self.assertIn("hint", r)

    def test_rc_nonzero_no_files(self):
        code, r = self.run_main([URL, "-o", str(self.outdir)],
                                ["ERROR: Unsupported URL"], rc=1)
        self.assertEqual(code, 1)
        self.assertFalse(r["ok"])
        self.assertIn("hint", r)
        self.assertIn("log_tail", r)

    def test_playlist_partial_reports_failed_entries(self):
        f = self._file()
        meta = {"_type": "playlist", "title": "PL", "extractor_key": "Youtube",
                "entries": [{"id": str(i)} for i in range(3)]}
        with mock.patch.object(dv, "fetch_meta", return_value=meta):
            code, r = self.run_main([URL, "--playlist", "-o", str(self.outdir)],
                                    [f"VIDEO_FILE:{f}"], rc=1)
        self.assertEqual(code, 1)
        self.assertFalse(r["ok"])
        self.assertTrue(r["partial"])
        self.assertEqual(r["playlist_entries"], 3)
        self.assertEqual(r["failed_entries"], 2)

    def test_playlist_guard_over_20(self):
        meta = {"_type": "playlist", "title": "PL",
                "entries": [{"id": str(i)} for i in range(21)]}
        with mock.patch.object(dv, "fetch_meta", return_value=meta):
            code, r = self.run_main([URL, "--playlist", "-o", str(self.outdir)], [])
        self.assertEqual(code, 1)
        self.assertFalse(r["ok"])
        self.assertIn("数量过大", r["error"])

    def test_meta_no_retry_on_deterministic_error(self):
        m = mock.MagicMock(side_effect=Exception("ERROR: Unsupported URL"))
        with mock.patch.object(dv, "fetch_meta", m):
            code, _r = self.run_main([URL, "--playlist", "-o", str(self.outdir)], [])
        self.assertEqual(code, 1)
        self.assertEqual(m.call_count, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
