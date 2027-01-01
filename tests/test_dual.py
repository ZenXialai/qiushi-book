# -*- coding: utf-8 -*-
"""PDF / Word 双格式产品化回归测试：图片自愈、真实 Word、网页任务与下载。

    python -m unittest discover -s tests -v

全部用临时目录和本地回环，不访问外网；Word 构建约数百毫秒，不需要安装 Office。
"""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).resolve().parent / "fixture"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from imagekit import (ImageAssetError, normalize_image, repair_issue_images,  # noqa: E402
                      validate_issue_images)


def encoded(im: Image.Image, fmt: str, **kw) -> bytes:
    out = io.BytesIO()
    im.save(out, format=fmt, **kw)
    return out.getvalue()


class TempMixin(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="qiushi-dual-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)


class ImageKitTest(TempMixin):
    def test_rgb_jpeg_and_rgba_png_are_preserved_without_reencoding(self) -> None:
        jpeg = encoded(Image.new("RGB", (7, 3), "#e0d8c8"), "JPEG", quality=90)
        n = normalize_image(jpeg, "x.jpg")
        self.assertEqual((n.ext, n.format, n.width, n.height, n.converted), (".jpg", "JPEG", 7, 3, False))
        self.assertEqual(n.data, jpeg)
        png = encoded(Image.new("RGBA", (4, 2), (20, 40, 60, 128)), "PNG")
        n = normalize_image(png, "x.png")
        self.assertEqual((n.ext, n.format, n.mode if hasattr(n, "mode") else n.format), (".png", "PNG", "PNG"))
        self.assertFalse(n.converted)
        self.assertEqual(n.data, png)

    def test_palette_png_becomes_stable_rgb_png(self) -> None:
        raw = encoded(Image.new("P", (5, 3), 2), "PNG")
        n = normalize_image(raw, "palette.png")
        self.assertEqual((n.ext, n.format, n.width, n.height), (".png", "PNG", 5, 3))
        self.assertTrue(n.converted)
        with Image.open(io.BytesIO(n.data)) as im:
            self.assertEqual((im.format, im.mode, im.size), ("PNG", "RGB", (5, 3)))

    def test_transparent_webp_is_flattened_to_rgb_jpeg_on_white(self) -> None:
        src = Image.new("RGBA", (3, 2), (0, 0, 0, 0))
        src.putpixel((0, 0), (220, 20, 20, 255))
        n = normalize_image(encoded(src, "WEBP", lossless=True), "from-cdn.png")
        self.assertEqual((n.ext, n.format, n.width, n.height), (".jpg", "JPEG", 3, 2))
        self.assertTrue(n.converted)
        with Image.open(io.BytesIO(n.data)) as im:
            self.assertEqual((im.format, im.mode), ("JPEG", "RGB"))
            r, g, b = im.getpixel((0, 0))
            self.assertLess(g, 45)
            self.assertLess(b, 45)
            r, g, b = im.getpixel((2, 1))
            self.assertGreater(min(r, g, b), 240)

    def test_empty_and_broken_images_report_source_without_dumping_bytes(self) -> None:
        for raw, hint in ((b"", "empty.jpg"), (b"not an image at all", "broken.png")):
            with self.subTest(hint=hint):
                with self.assertRaises(ImageAssetError) as ctx:
                    normalize_image(raw, hint)
                self.assertIn(hint, str(ctx.exception))

    def test_repair_renames_by_real_content_drops_wrong_ext_and_updates_metadata(self) -> None:
        base = self.tmp / "img"
        base.mkdir()
        (base / "photo.jpg").write_bytes(encoded(Image.new("RGB", (13, 7), "#88aa66"), "PNG"))
        issue = {"issue": {"cover": ""}, "articles": [{"blocks": [
            {"t": "p", "runs": [{"x": "正文"}]},
            {"t": "img", "src": "img/photo.jpg", "w": 800, "h": 500},
        ]}]}
        self.assertTrue(any("后缀" in x or "尺寸" in x for x in validate_issue_images(issue, self.tmp)))
        logs: list[str] = []
        stats = repair_issue_images(issue, self.tmp, strict=True, log=logs.append)
        block = issue["articles"][0]["blocks"][1]
        self.assertEqual((block["src"], block["w"], block["h"]), ("img/photo.png", 13, 7))
        self.assertFalse((base / "photo.jpg").exists())
        self.assertTrue((base / "photo.png").exists())
        self.assertEqual(stats, {"checked": 1, "converted": 1, "fixed": 1})
        self.assertTrue(any("photo.jpg → img/photo.png" in x for x in logs))
        self.assertEqual(validate_issue_images(issue, self.tmp), [])

    def test_repair_counts_metadata_only_fix(self) -> None:
        """真实编码本来就兼容，但缓存里的宽高写错时也必须报告 fixed 让调用方写回 JSON。"""
        base = self.tmp / "img"
        base.mkdir()
        raw = encoded(Image.new("RGB", (9, 4), "#aabbcc"), "JPEG", quality=88)
        (base / "ok.jpg").write_bytes(raw)
        issue = {"issue": {}, "articles": [{"blocks": [{"t": "img", "src": "img/ok.jpg", "w": 9, "h": 1}]}]}
        self.assertTrue(any("尺寸" in x for x in validate_issue_images(issue, self.tmp)))
        stats = repair_issue_images(issue, self.tmp, strict=True, log=lambda _: None)
        self.assertEqual(stats, {"checked": 1, "converted": 0, "fixed": 1})
        self.assertEqual((base / "ok.jpg").read_bytes(), raw)
        self.assertEqual(issue["articles"][0]["blocks"][0]["h"], 4)
        self.assertEqual(validate_issue_images(issue, self.tmp), [])

    def test_missing_or_broken_is_strict_or_lenient_as_requested(self) -> None:
        base = self.tmp / "img"
        base.mkdir()
        (base / "missing.png").write_bytes(b"not really a png")
        issue = {"issue": {"cover": "img/absent.jpg"}, "articles": [{"blocks": [
            {"t": "img", "src": "img/missing.png", "w": 1, "h": 1}]}]}
        logs: list[str] = []
        stats = repair_issue_images(issue, self.tmp, strict=False, log=logs.append)
        self.assertEqual(stats["checked"], 2)
        self.assertTrue(any("缺失" in x for x in logs))
        self.assertTrue(any("无法解码" in x for x in logs))
        with self.assertRaises(ImageAssetError) as ctx:
            repair_issue_images(issue, self.tmp, strict=True, log=lambda _: None)
        self.assertIn("absent.jpg", str(ctx.exception))
        self.assertIn("missing.png", str(ctx.exception))
        self.assertTrue(validate_issue_images(issue, self.tmp))


class WordDocumentTest(TempMixin):
    def test_real_docx_keeps_paragraph_after_image_and_embeds_two_pictures(self) -> None:
        from docx import Document

        shutil.copytree(FIXTURE / "img", self.tmp / "img")
        issue = json.loads((FIXTURE / "issue.json").read_text(encoding="utf-8"))
        blocks = issue["articles"][1]["blocks"]
        at = next(i for i, b in enumerate(blocks) if b["t"] == "img")
        blocks.insert(at + 1, {"t": "p", "runs": [{"x": "图片之后新增的段落不能丢。"}]})
        js = self.tmp / "issue.json"
        js.write_text(json.dumps(issue, ensure_ascii=False), encoding="utf-8")
        out = self.tmp / "book.docx"
        env = dict(os.environ, PYTHONUTF8="1")
        r = subprocess.run([sys.executable, str(ROOT / "build_docx.py"), str(js), str(out)],
                           cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("2 articles, 1 images", r.stdout)
        self.assertTrue(out.read_bytes().startswith(b"PK"))
        doc = Document(str(out))
        texts = [p.text for p in doc.paragraphs]
        self.assertIn("图片之后新增的段落不能丢。", texts)
        self.assertIn("深度调研", texts)                   # 普通正文段落，不是图片
        self.assertEqual(len(doc.inline_shapes), 2)       # 封面 + 一篇正文的插图
        self.assertEqual(doc.core_properties.title, "求是 2026年第1期（可编辑版）")
        self.assertGreaterEqual(len([p for p in doc.paragraphs if p.style.name == "Heading 1"]), 2)


class WebAppTest(TempMixin):
    def setUp(self) -> None:
        super().setUp()
        from web import app
        self.app = app
        self.work = self.tmp / "work"
        self.out = self.tmp / "out"
        self.work.mkdir()
        shutil.copytree(FIXTURE / "img", self.work / "img")
        self.js = self.work / "issue-2027-01.json"
        issue = json.loads((FIXTURE / "issue.json").read_text(encoding="utf-8"))
        issue["issue"].update(year=2027, no=1)
        self.issue = issue
        self.js.write_text(json.dumps(issue, ensure_ascii=False), encoding="utf-8")
        self.calls: list[list[str]] = []
        self.fail_pdf = False

    def fake_stream(self, job, cmd, stage, base_pct, span, weight_of=None):
        self.calls.append([str(x) for x in cmd])
        job.add(stage)
        script = Path(cmd[1]).name if len(cmd) > 1 else ""
        if script == "extract.py":
            return 0
        if script == "build.py":
            (self.work / cmd[3]).write_text("// stub\n", encoding="utf-8")
            return 0
        if script == "build_docx.py":
            (self.work / cmd[3]).write_bytes(b"PK\x03\x04docx-stub")
            return 0
        if "compile" in cmd:
            if self.fail_pdf:
                return 1
            (self.work / cmd[cmd.index("compile") + 2]).write_bytes(b"%PDF-1.4\nstub")
            return 0
        return 1

    def run_job(self, formats=None) -> object:
        job = self.app.Job(2027, 1, formats)
        patches = [mock.patch.object(self.app, "WORK", self.work),
                   mock.patch.object(self.app, "OUT_DIR", self.out),
                   mock.patch.object(self.app, "run_stream", side_effect=self.fake_stream),
                   mock.patch.object(self.app, "find_typst", return_value="typst")]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.app.run_job(job)
        return job

    def test_normalize_formats(self) -> None:
        f = self.app.normalize_formats
        self.assertEqual(f(None), ["pdf", "docx"])
        self.assertEqual(f("both"), ["pdf", "docx"])
        self.assertEqual(f(" PDF "), ["pdf"])
        self.assertEqual(f("word"), ["docx"])
        self.assertEqual(f("docx"), ["docx"])
        for bad in ("html", "zip", object()):
            with self.assertRaises(ValueError):
                f(bad)

    def test_both_formats_are_archived_and_exposed_in_snap(self) -> None:
        job = self.run_job()
        self.assertEqual(job.state, "done", job.log)
        self.assertEqual(job.failures, {})
        self.assertEqual(job.files["pdf"].name, "求是2027年第1期-精排版.pdf")
        self.assertEqual(job.files["docx"].name, "求是2027年第1期-可编辑版.docx")
        snap = job.snap()
        self.assertTrue(snap["has_file"])
        self.assertEqual([x["kind"] for x in snap["files"]], ["pdf", "docx"])
        self.assertEqual([x["label"] for x in snap["files"]], ["PDF 精排版", "Word 可编辑版"])
        self.assertIsNone(snap["files"][1]["pages"])
        self.assertTrue(all(x["size"] > 0 for x in snap["files"]))
        scripts = [Path(c[1]).name for c in self.calls if len(c) > 1]
        self.assertIn("build.py", scripts)
        self.assertIn("build_docx.py", scripts)
        self.assertEqual(snap["pct"], 100.0)

    def test_pdf_failure_keeps_downloadable_word_and_marks_partial(self) -> None:
        self.fail_pdf = True
        job = self.run_job()
        self.assertEqual(job.state, "partial", job.log)
        self.assertIn("pdf", job.failures)
        self.assertNotIn("docx", job.failures)
        snap = job.snap()
        self.assertEqual([x["kind"] for x in snap["files"]], ["docx"])
        self.assertEqual(snap["name"], "求是2027年第1期-可编辑版.docx")
        self.assertIsNone(snap["pages"])
        self.assertIn("PDF", snap["error"])
        self.assertTrue((self.out / snap["name"]).exists())

    def test_word_only_never_invokes_typst_or_pdf_builder(self) -> None:
        job = self.run_job(["docx"])
        self.assertEqual(job.state, "done", job.log)
        self.assertEqual(list(job.files), ["docx"])
        self.assertTrue(all("compile" not in c for c in self.calls))
        scripts = [Path(c[1]).name for c in self.calls if len(c) > 1]
        self.assertNotIn("build.py", scripts)
        self.assertIn("build_docx.py", scripts)

    def test_run_job_self_heals_wrong_image_extension_and_persists_json(self) -> None:
        raw = encoded(Image.new("RGB", (16, 9), "#c0d0e0"), "PNG")
        (self.work / "img/a01_1.jpg").write_bytes(raw)
        block = next(b for b in self.issue["articles"][1]["blocks"] if b["t"] == "img")
        block.update(src="img/a01_1.jpg", w=1, h=1)
        self.js.write_text(json.dumps(self.issue, ensure_ascii=False), encoding="utf-8")
        job = self.run_job(["docx"])
        self.assertEqual(job.state, "done", job.log)
        self.assertFalse((self.work / "img/a01_1.jpg").exists())
        self.assertTrue((self.work / "img/a01_1.png").exists())
        saved = json.loads(self.js.read_text(encoding="utf-8"))
        block = next(b for b in saved["articles"][1]["blocks"] if b["t"] == "img")
        self.assertEqual((block["src"], block["w"], block["h"]), ("img/a01_1.png", 16, 9))
        self.assertTrue(any("图片自愈" in x for x in job.log))

    def test_download_route_returns_both_real_mime_types_and_names(self) -> None:
        job = self.run_job()
        self.assertEqual(job.state, "done", job.log)
        self.out.mkdir(exist_ok=True)
        with mock.patch.dict(self.app.JOBS, {job.id: job}, clear=False):
            server = ThreadingHTTPServer(("127.0.0.1", 0), self.app.Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for kind in ("pdf", "docx"):
                    with self.subTest(kind=kind):
                        url = "http://127.0.0.1:%d/api/download?id=%s&kind=%s" % (server.server_port, job.id, kind)
                        with urllib.request.urlopen(url, timeout=5) as resp:
                            self.assertEqual(resp.status, 200)
                            self.assertEqual(resp.headers.get_content_type(), self.app.MIME_TYPES[kind])
                            self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
                            self.assertIn("attachment;", resp.headers.get("Content-Disposition"))
                            self.assertIn("UTF-8''", resp.headers.get("Content-Disposition"))
                            self.assertEqual(resp.read(), job.files[kind].read_bytes())
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen("http://127.0.0.1:%d/api/download?id=%s&kind=zip" % (server.server_port, job.id), timeout=5)
                self.assertEqual(ctx.exception.code, 404)
                ctx.exception.close()
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
