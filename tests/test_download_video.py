#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""download_video.py 的离线单元测试（不联网）：参数组装与错误诊断。"""
import importlib.util
import os
import pathlib
import sys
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
            self.assertTrue(got.endswith("ffprobe") or got.endswith("ffprobe.exe"))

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
