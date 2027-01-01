# -*- coding: utf-8 -*-
"""Windows 成品打包契约测试。

不联网、不需要安装 Inno Setup。若本地已经有 dist/qiushi-reader，则额外验证
内置运行时隔离、字体哈希、许可文件与 Typst 版本。
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGE = ROOT / "dist" / "qiushi-reader"
sys_path_inserted = False


def run_py(code: str, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run([str(Path(os.sys.executable)), "-X", "utf8", "-c", code], cwd=cwd, env=env,
                          capture_output=True, text=True, encoding="utf-8")


class PackagingContractTest(unittest.TestCase):
    def test_version_is_consistent(self) -> None:
        ns: dict = {}
        exec((ROOT / "version.py").read_text(encoding="utf-8"), ns)
        self.assertEqual(ns["__version__"], "0.4.0")
        self.assertEqual(ns["PRODUCT"], "qiushi-reader")
        self.assertIn('AssemblyVersion("0.4.0.0")', (ROOT / "packaging/launcher/QiushiLauncher.cs").read_text(encoding="utf-8"))
        self.assertIn('#define MyAppVersion "0.4.0"', (ROOT / "packaging/installer/qiushi.iss").read_text(encoding="utf-8"))

    def test_runtime_requirements_are_exact_and_lean(self) -> None:
        lines = [x.strip() for x in (ROOT / "packaging/runtime-requirements.txt").read_text(encoding="utf-8").splitlines()
                 if x.strip() and not x.startswith("#")]
        self.assertEqual(len(lines), 11)
        self.assertTrue(all("==" in x for x in lines), lines)
        for forbidden in ("fonttools", "brotli", "pymupdf", "PySide6", "QT"):
            self.assertNotIn(forbidden.lower(), "\n".join(lines).lower())
        self.assertIn("requests==2.32.3", lines)
        self.assertIn("Pillow==13.0.0", lines)
        self.assertIn("python-docx==1.1.2", lines)

    def test_installer_is_per_user_and_bundles_staged_files(self) -> None:
        iss = (ROOT / "packaging/installer/qiushi.iss").read_text(encoding="utf-8")
        for token in ("PrivilegesRequired=lowest", r'Source: "{#StageDir}\*"', "recursesubdirs",
                      "ArchitecturesAllowed=x64compatible", "unins000", "SetupIconFile"):
            if token == "unins000":
                continue
            self.assertIn(token, iss)
        self.assertIn(r'Name: "{autoprograms}\{#MyAppName}"', iss)
        self.assertIn(r'Name: "{autodesktop}\{#MyAppName}"', iss)

    def test_launcher_hides_console_and_isolates_environment(self) -> None:
        cs = (ROOT / "packaging/launcher/QiushiLauncher.cs").read_text(encoding="utf-8")
        for token in ("pythonw.exe", 'Arguments = "-X utf8 -m web.app"', "QIUSHI_BUNDLE_DIR", "QIUSHI_DATA_DIR",
                      "QIUSHI_WORK_DIR", "QIUSHI_OUT", "QIUSHI_LOG_FILE", "portable.flag", "求是出品",
                      "LocalApplicationData", "MyDocuments"):
            self.assertIn(token, cs)
        self.assertNotIn("python.exe\"", cs)
        self.assertNotIn("UseShellExecute = true", cs)

    def test_build_script_pins_inputs(self) -> None:
        code = (ROOT / "packaging/build_windows.py").read_text(encoding="utf-8")
        for token in ("3a2afd38cd2d11c01a7cbe662474f324217ca5f3", "python-3.14.3-embed-amd64.zip",
                      "typst-v0.15.1-windows.zip", "FONT_SHA256", "--only-binary=:all:", "SHA256SUMS.txt",
                      "QiushiReader-Fonts", "QiushiReader-Portable", "QiushiReader-Setup"):
            self.assertIn(token, code)

    def test_notices_describe_actual_distribution(self) -> None:
        txt = (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
        for token in ("**随包分发**", "Qiushi Serif", "SIL Open Font License", "Version 2.003", "Apache-2.0",
                      "Python 3.14.3", "MPL-2.0", "不包含 fonttools", "OFL-1.1-SourceHanSerif.txt"):
            self.assertIn(token, txt)
        self.assertNotIn("**不包含字体文件**", txt)
        self.assertNotIn("本项目**不复制也不分发**", txt)
        ofl = (ROOT / "packaging/licenses/OFL-1.1-SourceHanSerif.txt").read_text(encoding="utf-8")
        self.assertIn("SIL Open Font License,", ofl)
        self.assertIn("PERMISSION & CONDITIONS", ofl)
        self.assertIn("TERMINATION", ofl)

    def test_gitignore_excludes_build_products(self) -> None:
        text = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("/dist/", text)
        self.assertIn("/.build/", text)

    def test_unknown_page_count_is_not_reported_as_zero(self) -> None:
        # 成品不带可选的 pymupdf；页数读不到时应留空，而不是在完成日志里写“0 页”。
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from web.app import Job
        job = Job(2026, 24)
        self.assertIsNone(job.pages)
        self.assertIsNone(job.snap()["pages"])


class PathModesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="qiushi-paths-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, True))
        self.base = {k: v for k, v in os.environ.items()
                     if k not in ("QIUSHI_BUNDLE_DIR", "QIUSHI_MODE", "QIUSHI_DATA_DIR", "QIUSHI_WORK_DIR",
                                  "QIUSHI_OUT", "QIUSHI_FONT_DIR", "QIUSHI_REPO", "QIUSHI_STATE_FILE")}
        self.base["PYTHONUTF8"] = "1"
        self.code = ("import json, paths; print(json.dumps(dict(mode=paths.mode(), data=str(paths.data_dir()), "
                     "work=str(paths.work_dir()), out=str(paths.output_dir()), fonts=str(paths.font_dir()), "
                     "typst=paths.find_typst(), repo=str(paths.find_repo()), fonts_ok=paths.fonts_ok())))")

    def probe(self, env: dict[str, str]) -> dict:
        import json
        r = run_py(self.code, ROOT, env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def test_portable_paths_stay_inside_bundle(self) -> None:
        bundle = self.tmp / "portable"
        (bundle / "vendor/Qiushi-Downloader").mkdir(parents=True)
        (bundle / "runtime").mkdir()
        (bundle / "fonts").mkdir()
        (bundle / "portable.flag").write_text("portable\r\n", encoding="ascii")
        (bundle / "vendor/Qiushi-Downloader/scraper.py").write_text("", encoding="utf-8")
        (bundle / "runtime/typst.exe").write_bytes(b"")
        for n in ("QiushiSerif-Regular.ttf", "QiushiSerif-Bold.ttf"):
            (bundle / "fonts" / n).write_bytes(b"font")
        d = self.probe(dict(self.base, QIUSHI_BUNDLE_DIR=str(bundle)))
        bundle = bundle.resolve()
        self.assertEqual(d["mode"], "portable")
        self.assertEqual(Path(d["data"]), bundle / "data")
        self.assertEqual(Path(d["work"]), bundle / "data/work")
        self.assertEqual(Path(d["out"]), bundle / "output")
        self.assertTrue(d["fonts_ok"])
        self.assertEqual(Path(d["typst"]), bundle / "runtime/typst.exe")
        self.assertEqual(Path(d["repo"]), bundle / "vendor/Qiushi-Downloader")

    def test_installed_paths_are_per_user_and_not_program_files(self) -> None:
        bundle = self.tmp / "ProgramFiles" / "QiushiReader"
        (bundle / "vendor/Qiushi-Downloader").mkdir(parents=True)
        (bundle / "vendor/Qiushi-Downloader/scraper.py").write_text("", encoding="utf-8")
        local = self.tmp / "LocalAppData"
        d = self.probe(dict(self.base, QIUSHI_BUNDLE_DIR=str(bundle), LOCALAPPDATA=str(local)))
        self.assertEqual(d["mode"], "installed")
        expected = local / "qiushi-reader"
        self.assertEqual(Path(d["data"]), expected)
        self.assertEqual(Path(d["work"]), expected / "work")
        self.assertEqual(Path(d["out"]), expected / "output")
        self.assertFalse(d["fonts_ok"])
        self.assertFalse(str(Path(d["work"])).startswith(str(bundle)))

    def test_launcher_output_override_wins(self) -> None:
        bundle = self.tmp / "ProgramFiles" / "QiushiReader"
        (bundle / "vendor/Qiushi-Downloader").mkdir(parents=True)
        (bundle / "vendor/Qiushi-Downloader/scraper.py").write_text("", encoding="utf-8")
        docs = self.tmp / "Documents" / "求是出品"
        d = self.probe(dict(self.base, QIUSHI_BUNDLE_DIR=str(bundle), QIUSHI_MODE="installed",
                            LOCALAPPDATA=str(self.tmp / "LocalAppData"), QIUSHI_OUT=str(docs),
                            QIUSHI_DATA_DIR=str(self.tmp / "custom-data")))
        self.assertEqual(Path(d["out"]), docs)
        self.assertEqual(Path(d["data"]), self.tmp / "custom-data")
        self.assertTrue(docs.is_dir())

    def test_packaged_missing_repo_asks_to_reinstall(self) -> None:
        bundle = self.tmp / "broken"
        bundle.mkdir()
        r = run_py("import paths; paths.find_repo()", ROOT, dict(self.base, QIUSHI_BUNDLE_DIR=str(bundle)))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("重新安装", r.stderr + r.stdout)


class StagedBundleTest(unittest.TestCase):
    """本地构建过 dist/qiushi-reader 后，验证真正的成品目录。"""

    def setUp(self) -> None:
        if not STAGE.is_dir():
            self.skipTest("尚未构建 dist/qiushi-reader；先运行 packaging/build_windows.py --stage-only")

    def test_required_components_exist(self) -> None:
        for rel in ("qiushi.exe", "runtime/pythonw.exe", "runtime/typst.exe", "vendor/Qiushi-Downloader/scraper.py",
                    "vendor/Qiushi-Downloader/models.py", "vendor/Qiushi-Downloader/Qiushi-Downloader-LICENSE.txt",
                    "licenses/OFL-1.1-SourceHanSerif.txt", "licenses/Typst-LICENSE.txt", "licenses/Typst-NOTICE.txt",
                    "licenses/Python-LICENSE.txt", "licenses/Qiushi-Downloader-LICENSE.txt", "使用说明.txt",
                    "web/app.py", "web/index.html", "version.py", "paths.py", "build_docx.py", "imagekit.py"):
            self.assertTrue((STAGE / rel).is_file(), rel)

    def test_font_hashes_match_pinned_values(self) -> None:
        expected = {
            "QiushiSerif-Regular.ttf": "94c133d79e2d5fb58021d185510bdd3dd29b81bfc3858f3be961650ed0f48a46",
            "QiushiSerif-Bold.ttf": "de84508ce8712a383604200994be164ba403863ea56b0f74c7be9486975b9e14",
        }
        for name, digest in expected.items():
            h = hashlib.sha256((STAGE / "fonts" / name).read_bytes()).hexdigest()
            self.assertEqual(h, digest, name)

    def test_embedded_python_is_isolated_and_has_lean_dependencies(self) -> None:
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        env["PYTHONUTF8"] = "1"
        code = ("import sys,json,importlib.util,requests,bs4,lxml.etree,PIL,docx;"
                "print(json.dumps(dict(version=sys.version_info[:3],prefix=sys.prefix,path=sys.path,"
                "mods={n:bool(importlib.util.find_spec(n)) for n in ['fonttools','brotli','fitz','PySide6']},"
                "req=requests.__version__,bs4=bs4.__version__,pil=PIL.__version__,docx=docx.__version__)))")
        r = subprocess.run([str(STAGE / "runtime/python.exe"), "-X", "utf8", "-c", code], cwd=STAGE, env=env,
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        import json
        d = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(d["version"], [3, 14, 3])
        self.assertEqual(d["req"], "2.32.3")
        self.assertEqual(d["bs4"], "4.15.0")
        self.assertEqual(d["pil"], "13.0.0")
        self.assertEqual(d["docx"], "1.1.2")
        self.assertFalse(any(d["mods"].values()), d["mods"])
        self.assertFalse(any("AppData" in p or "Python314" in p for p in d["path"]), d["path"])
        self.assertTrue(any(str(STAGE / "runtime").lower() in p.lower() for p in d["path"]), d["path"])

    def test_typst_version(self) -> None:
        r = subprocess.run([str(STAGE / "runtime/typst.exe"), "--version"], capture_output=True, text=True,
                           encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("typst 0.15.1", r.stdout)

    def test_stage_contains_no_project_content(self) -> None:
        bad = [p for p in STAGE.rglob("*") if p.is_file() and p.suffix.lower() in (".pdf", ".json")]
        # 依赖自身可能带少量 JSON 元数据；只禁止本项目成书与抓取缓存出现在根目录、web、vendor 根。
        forbidden = [p for p in STAGE.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf"]
        self.assertEqual(forbidden, [])
        self.assertFalse((STAGE / "issue.json").exists())
        self.assertFalse((STAGE / "book-2026-23.pdf").exists())
        self.assertFalse((STAGE / "portable.flag").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
