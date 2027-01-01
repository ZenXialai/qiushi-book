# -*- coding: utf-8 -*-
"""冒烟测试：不需要网络、上游仓库、字体，就能发现"改名没改引用"这类问题。

    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).resolve().parent / "fixture"

PY_FILES = ["build.py", "build_docx.py", "extract.py", "imagekit.py", "make.py", "make_fonts.py", "paths.py",
            "web/app.py", "web/list_issues.py"]
TYPST_CANDIDATES = [
    shutil.which("typst") or "",
    r"C:\Users\Administrator\AppData\Local\Microsoft\WinGet\Packages"
    r"\Typst.Typst_Microsoft.Winget.Source_8wekyb3d8bbwe"
    r"\typst-x86_64-pc-windows-msvc\typst.exe",
]


def typst() -> str | None:
    for c in TYPST_CANDIDATES:
        if c and Path(c).exists():
            return c
    return None


def child_env(**extra: str) -> dict[str, str]:
    """子进程统一用 UTF-8 输出，避免中文 Windows（GBK）下测试解码失败。"""
    env = dict(os.environ, PYTHONUTF8="1")
    env.update(extra)
    return env


class RepoTest(unittest.TestCase):
    def test_syntax(self) -> None:
        """所有脚本都能编译（语法错误/缩进错误第一时间暴露）。"""
        for rel in PY_FILES:
            with self.subTest(file=rel):
                src = (ROOT / rel).read_text(encoding="utf-8")
                compile(src, rel, "exec")

    def test_script_references_exist(self) -> None:
        """代码里引用的 foo.py 必须真的存在（曾经把 build2.py 改名成 build.py 漏改）。"""
        pattern = re.compile(r'"([\w./-]+\.py)"')
        for rel in ("make.py", "web/app.py"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for name in sorted(set(pattern.findall(text))):
                with self.subTest(referenced_from=rel, target=name):
                    found = (ROOT / name).exists() or (ROOT / "web" / name).exists()
                    self.assertTrue(found, "%s 引用了不存在的 %s" % (rel, name))

    def test_start_bat_is_crlf_ascii(self) -> None:
        """批处理必须是 CRLF + 纯 ASCII，否则 cmd 解析会错乱（真实踩过的坑）。"""
        data = (ROOT / "web" / "start.bat").read_bytes()
        self.assertIn(b"\r\n", data)
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"), "存在裸 LF")
        self.assertEqual([b for b in data if b > 127], [], "含非 ASCII 字节")

    def test_no_hardcoded_machine_paths(self) -> None:
        """不能把开发机路径写死，否则别人 clone 下来就跑不了。"""
        bad = ("D:\\\\Documents", "求是PDF", "C:\\\\Users\\\\Administrator")
        for rel in PY_FILES:
            text = (ROOT / rel).read_text(encoding="utf-8")
            for token in bad:
                with self.subTest(file=rel, token=token):
                    self.assertNotIn(token, text)

    def test_bat_crlf_in_git_attributes(self) -> None:
        attrs = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("*.bat -text", attrs)


class BuildTest(unittest.TestCase):
    def test_build_fixture(self) -> None:
        """从 fixture 生成 Typst 文档，检查关键结构都在。"""
        tmp = Path(tempfile.mkdtemp(prefix="qiushi-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        shutil.copytree(FIXTURE / "img", tmp / "img")
        out = tmp / "book.typ"
        r = subprocess.run([sys.executable, str(ROOT / "build.py"),
                            str(FIXTURE / "issue.json"), str(out)],
                           cwd=ROOT, env=child_env(), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        typ = out.read_text(encoding="utf-8")
        for token in ("#set page(width:", "目录", "一篇带图片与引用的测试文章",
                      "深度调研", "#figure(", "caption:", "qiushi serif"):
            with self.subTest(token=token):
                self.assertIn(token.lower(), typ.lower())
        # 两篇文章 -> 两条一级书签
        self.assertEqual(typ.count("#heading(level: 1"), 2)

    def test_typst_compiles_if_available(self) -> None:
        """本机有 typst 时，顺带验证生成的 .typ 能被编译。"""
        exe = typst()
        if not exe:
            self.skipTest("没有 typst，跳过")
        tmp = Path(tempfile.mkdtemp(prefix="qiushi-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        shutil.copytree(FIXTURE / "img", tmp / "img")
        subprocess.run([sys.executable, str(ROOT / "build.py"),
                        str(FIXTURE / "issue.json"), str(tmp / "book.typ")],
                       cwd=ROOT, env=child_env(), check=True, capture_output=True)
        r = subprocess.run([exe, "compile", str(tmp / "book.typ"), str(tmp / "book.pdf")],
                           cwd=ROOT, env=child_env(), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertTrue((tmp / "book.pdf").stat().st_size > 10000)


class PathsTest(unittest.TestCase):
    def test_output_dir_env(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="qiushi-out-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        env = child_env(QIUSHI_OUT=str(tmp / "books"))
        r = subprocess.run([sys.executable, "-c",
                            "import paths;print(paths.output_dir())"],
                           cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("books", r.stdout)

    def test_find_repo_message(self) -> None:
        """找不到上游仓库时，要给清楚的提示而不是抛栈。"""
        tmp = Path(tempfile.mkdtemp(prefix="qiushi-norepo-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        code = ("import paths;"
                "paths.ROOT = __import__('pathlib').Path(%r);"
                "print(paths.find_repo())" % str(tmp))
        env = child_env()
        env.pop("QIUSHI_REPO", None)
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                           capture_output=True, text=True, encoding="utf-8")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Qiushi-Downloader", r.stderr + r.stdout)


class MakeCliTest(unittest.TestCase):
    """期号定位与缓存命名回归测试（不联网、不依赖 typst）。"""

    def setUp(self) -> None:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        import make
        self.make = make
        self.tmp = Path(tempfile.mkdtemp(prefix="qiushi-make-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.project = self.tmp / "project"
        self.project.mkdir()
        (self.project / "fonts").mkdir()
        self.calls: list[list[str]] = []

    def fake_run(self, cmd: list[str]) -> None:
        self.calls.append([str(x) for x in cmd])
        script = Path(cmd[1]).name if len(cmd) > 1 else ""
        if script == "extract.py":
            opts = {cmd[i]: cmd[i + 1] for i in range(2, len(cmd), 2)}
            year, no = int(opts["--year"]), int(opts["--issue"])
            data = {"issue": {"title": "%d年第%d期" % (year, no), "year": year, "no": no,
                              "publish": "2026-12-01 09:00:00", "n_articles": 0, "n_images": 0},
                    "articles": []}
            (self.project / opts["--out"]).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        elif script == "build.py":
            (self.project / cmd[3]).write_text("// stub\n", encoding="utf-8")
        elif script == "build_docx.py":
            (self.project / cmd[3]).write_bytes(b"PK\x03\x04docx-stub")
        elif "compile" in cmd:
            (self.project / cmd[cmd.index("compile") + 2]).write_bytes(b"%PDF-1.4\n")

    def run_make(self, argv: list[str], probe: dict | None = None, typst_side_effect=None) -> None:
        m = self.make
        patches = [mock.patch.object(m, "ROOT", self.project),
                   mock.patch.object(m, "run", side_effect=self.fake_run),
                   mock.patch.object(m, "typst", side_effect=typst_side_effect) if typst_side_effect else
                   mock.patch.object(m, "typst", return_value="typst"),
                   mock.patch.dict(os.environ, {"QIUSHI_WORK_DIR": str(self.project)})]
        probe_mock = mock.patch.object(m, "resolve_target", return_value=probe)
        # main() 会打印中文进度/完成信息；捕获输出，避免非中文 Windows 的 cp1252 管道编码报错。
        with patches[0], patches[1], patches[2], patches[3], probe_mock as resolve, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            m.main(argv + ["--out", str(self.tmp / "books")])
        self.last_output = out.getvalue()
        self.probe_mock = resolve

    def extracts(self) -> list[list[str]]:
        return [c for c in self.calls if len(c) > 1 and Path(c[1]).name == "extract.py"]

    def test_issue_only_uses_target_issue_for_all_files(self) -> None:
        """只给 --issue 时，缓存与成书都跟目标期号走，而不是运行时最新一期。"""
        self.run_make(["--issue", "23"], probe={"year": 2026, "no": 23})
        extracts = self.extracts()
        self.assertEqual(len(extracts), 1)
        self.assertIn("issue-2026-23.json", extracts[0])
        self.assertIn("img/2026-23", extracts[0])
        self.assertIn("--year", extracts[0])
        self.assertIn("--issue", extracts[0])
        self.assertFalse((self.project / "issue-2026-24.json").exists())
        self.assertTrue((self.project / "issue-2026-23.json").exists())
        self.assertTrue((self.tmp / "books" / "求是2026年第23期-精排版.pdf").exists())
        self.assertTrue((self.tmp / "books" / "求是2026年第23期-可编辑版.docx").exists())
        self.assertFalse((self.tmp / "books" / "求是2026年第24期-精排版.pdf").exists())

    def test_word_only_never_needs_typst(self) -> None:
        """只要 Word 时不应调用 Typst，也不应生成 PDF。"""
        self.run_make(["--year", "2026", "--issue", "24", "--format", "word"],
                      typst_side_effect=AssertionError("Word 模式不应找 Typst"))
        scripts = [Path(c[1]).name for c in self.calls if len(c) > 1]
        self.assertIn("build_docx.py", scripts)
        self.assertNotIn("build.py", scripts)
        self.assertFalse(any("compile" in c for c in self.calls))
        books = self.tmp / "books"
        self.assertFalse((books / "求是2026年第24期-精排版.pdf").exists())
        self.assertTrue((books / "求是2026年第24期-可编辑版.docx").exists())

    def test_mismatched_legacy_cache_is_refetched(self) -> None:
        """旧版留下的错名缓存（issue-2026-24.json 实为23期）不能被复用。"""
        stale = self.project / "issue-2026-24.json"
        stale.write_text(json.dumps({"issue": {"year": 2026, "no": 23, "publish": "2026-12-01 09:00:00",
                                               "n_articles": 0, "n_images": 0}, "articles": []}),
                         encoding="utf-8")
        self.run_make(["--year", "2026", "--issue", "24"])
        self.probe_mock.assert_not_called()
        self.assertEqual(len(self.extracts()), 1)
        issue = json.loads(stale.read_text(encoding="utf-8"))["issue"]
        self.assertEqual((issue["year"], issue["no"]), (2026, 24))
        self.assertTrue((self.tmp / "books" / "求是2026年第24期-精排版.pdf").exists())
        self.assertFalse((self.tmp / "books" / "求是2026年第23期-精排版.pdf").exists())

    def test_matching_cache_is_reused(self) -> None:
        """文件名和内部期号一致时才允许跳过抓取。"""
        good = self.project / "issue-2026-23.json"
        good.write_text(json.dumps({"issue": {"year": 2026, "no": 23, "publish": "2026-12-01 09:00:00",
                                               "n_articles": 0, "n_images": 0}, "articles": []}),
                         encoding="utf-8")
        self.run_make(["--year", "2026", "--issue", "23"])
        self.assertEqual(self.extracts(), [])
        self.assertTrue((self.tmp / "books" / "求是2026年第23期-精排版.pdf").exists())


class RepoContentTest(unittest.TestCase):
    def test_gitignore_covers_artifacts(self) -> None:
        text = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for token in ("img/", "output/", "issue*.json", "*.pdf", "fonts/"):
            with self.subTest(token=token):
                self.assertIn(token, text)

    def test_no_content_tracked(self) -> None:
        """仓库里不许出现文章、图片、成书 PDF、字体（docs/ 的 README 截图除外）。"""
        if not (ROOT / ".git").exists():
            self.skipTest("不是 git 仓库")
        r = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8")
        if r.returncode != 0:
            self.skipTest("git 不可用")
        bad = []
        for line in r.stdout.splitlines():
            name = line.strip()
            if not name or name.startswith("docs/") or name.startswith("tests/fixture/"):
                continue
            if re.search(r"\.(pdf|jpe?g|png|ttf|otf)$", name) or name.startswith(("img/", "fonts/")):
                bad.append(name)
            if re.match(r"issue.*\.json$", Path(name).name):
                bad.append(name)
        self.assertEqual(bad, [], "仓库里不该有内容文件：%s" % bad)


if __name__ == "__main__":
    unittest.main(verbosity=2)
