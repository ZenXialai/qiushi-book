"""构建求是精排 Windows 成品（仅在发布时运行；普通用户无需执行）。

产物写入 dist/release：
  QiushiReader-Setup-<version>.exe  安装版（主推）
  QiushiReader-Portable-<version>.zip  免安装便携版
  QiushiReader-Fonts-<version>.zip  可选：给本机其他软件安装的字体包
  SHA256SUMS.txt

构建只需要一个 Python 3.14 x64 环境；会下载固定版本的嵌入式 Python / Typst，
并把运行所需 wheel 解包进 staging。成品不依赖用户的 Python、Typst、字体或 Git。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from version import __version__  # noqa: E402

DIST = REPO / "dist"
STAGE = DIST / "qiushi-reader"
PORTABLE_ROOT = DIST / "portable-stage" / "QiushiReader"
RELEASE = DIST / "release"
CACHE = REPO / ".build" / "cache"

PYTHON = {
    "name": "python-3.14.3-embed-amd64.zip",
    "url": "https://www.python.org/ftp/python/3.14.3/python-3.14.3-embed-amd64.zip",
    "sha256": "ad4961a479dedbeb7c7d113253f8db1b1935586b73c27488712beec4f2c894e6",
}
TYPST = {
    "name": "typst-v0.15.1-windows.zip",
    "url": "https://github.com/typst/typst/releases/download/v0.15.1/typst-x86_64-pc-windows-msvc.zip",
    "sha256": "19ce3551153c2fe7ee9fa2f95208310c8f4d3209fedb699e0333faf8913f6736",
}
UPSTREAM_COMMIT = "3a2afd38cd2d11c01a7cbe662474f324217ca5f3"
UPSTREAM_URL = "https://github.com/XHSecurity/Qiushi-Downloader.git"
UPSTREAM_FILES = ("scraper.py", "models.py", "LICENSE")
FONT_SHA256 = {
    "QiushiSerif-Regular.ttf": "94c133d79e2d5fb58021d185510bdd3dd29b81bfc3858f3be961650ed0f48a46",
    "QiushiSerif-Bold.ttf": "de84508ce8712a383604200994be164ba403863ea56b0f74c7be9486975b9e14",
}
APP_FILES = ("build.py", "build_docx.py", "extract.py", "imagekit.py", "make.py", "paths.py", "version.py")
WEB_FILES = ("app.py", "index.html", "list_issues.py")
LOGO_FILES = ("LICENSE", "THIRD-PARTY-NOTICES.md", "CHANGELOG.md")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    print("+", " ".join(str(c) for c in cmd[:8]), "..." if len(cmd) > 8 else "", flush=True)
    p = subprocess.run(cmd, text=True, encoding="utf-8", errors="replace", **kw)
    if p.returncode != 0:
        raise SystemExit(f"命令失败（{p.returncode}）：{cmd[0]}")
    return p


def safe_reset(path: Path) -> None:
    resolved = path.resolve()
    allowed = {DIST.resolve(), (DIST / "portable-stage").resolve()}
    if resolved not in allowed and DIST.resolve() not in resolved.parents:
        raise RuntimeError(f"拒绝清理意料之外的路径：{resolved}")
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def fetch(spec: dict) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    dest = CACHE / spec["name"]
    if not dest.is_file() or sha256(dest) != spec["sha256"]:
        print(f"下载 {spec['url']}", flush=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        req = urllib.request.Request(spec["url"], headers={"User-Agent": "qiushi-reader-builder"})
        with urllib.request.urlopen(req, timeout=120) as r, tmp.open("wb") as f:
            shutil.copyfileobj(r, f, length=1024 * 1024)
        if sha256(tmp) != spec["sha256"]:
            tmp.unlink(missing_ok=True)
            raise SystemExit(f"下载文件校验失败：{spec['name']}")
        tmp.replace(dest)
    if sha256(dest) != spec["sha256"]:
        raise SystemExit(f"SHA-256 不匹配：{dest}")
    return dest


def upstream_dir() -> Path:
    for c in (Path(os.environ["QIUSHI_UPSTREAM"]) if os.environ.get("QIUSHI_UPSTREAM") else None,
              REPO / "vendor" / "Qiushi-Downloader", CACHE / "Qiushi-Downloader"):
        if c is not None and (c / "scraper.py").is_file():
            if (c / ".git").exists():
                p = run(["git", "-C", str(c), "rev-parse", "HEAD"], capture_output=True)
                commit = p.stdout.strip()
                if commit != UPSTREAM_COMMIT:
                    raise SystemExit(f"上游检出提交不符：{commit} != {UPSTREAM_COMMIT}；请切到发布锁定的提交。")
            else:
                raise SystemExit(f"上游目录缺少 git 信息，无法校验固定提交：{c}")
            return c
    print("克隆固定版本的上游期号发现组件……", flush=True)
    c = CACHE / "Qiushi-Downloader"
    run(["git", "clone", "--no-checkout", UPSTREAM_URL, str(c)], stdout=subprocess.DEVNULL)
    run(["git", "-C", str(c), "checkout", "--detach", UPSTREAM_COMMIT], stdout=subprocess.DEVNULL)
    return upstream_dir()


def copy_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def build_bundle() -> None:
    print(f"== 组装求是精排 v{__version__} 运行目录 ==", flush=True)
    safe_reset(STAGE)
    py_zip = fetch(PYTHON)
    typ_zip = fetch(TYPST)
    up = upstream_dir()

    # 1) 应用源码
    for name in APP_FILES:
        copy_file(REPO / name, STAGE / name)
    for name in WEB_FILES:
        copy_file(REPO / "web" / name, STAGE / "web" / name)
    for name in LOGO_FILES:
        copy_file(REPO / name, STAGE / name)

    # 2) 内置字体（本项目从思源宋体实例化并改名的 OFL 衍生字重）
    for name, expected in FONT_SHA256.items():
        src = REPO / "fonts" / name
        if not src.is_file() or sha256(src) != expected:
            raise SystemExit(f"缺少字体或字体哈希不符：{src}。开发者请先运行 python make_fonts.py。")
        copy_file(src, STAGE / "fonts" / name)

    # 3) 上游：只带期号发现需要的三个文件，版本由 git 提交锁定
    for name in UPSTREAM_FILES:
        dst_name = "Qiushi-Downloader-LICENSE.txt" if name == "LICENSE" else name
        copy_file(up / name, STAGE / "vendor" / "Qiushi-Downloader" / dst_name)

    # 4) 嵌入式 Python
    runtime = STAGE / "runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(py_zip) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            if "/" in info.filename or "\\" in info.filename:
                raise SystemExit("Python 压缩包结构异常")
            z.extract(info, runtime)
    # ._pth 是隔离模式的白名单；把成品根目录（..）和 site-packages 加进 sys.path。
    # 刻意不写 import site：站点包是自包含的，避免混入用户机器上的 Python 包。
    (runtime / "python314._pth").write_text(
        "python314.zip\r\n.\r\n..\r\nLib\\site-packages\r\n", encoding="ascii", newline=""
    )

    # 5) 冻结的运行依赖：只用预编译 wheel，不把开发用 fonttools 打进成品
    site = runtime / "Lib" / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    run([
        sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input",
        "--only-binary=:all:", "--no-compile", "--target", str(site),
        "--requirement", str(REPO / "packaging" / "runtime-requirements.txt"),
    ])

    lic = STAGE / "licenses"
    lic.mkdir(parents=True, exist_ok=True)

    # 6) Typst
    with zipfile.ZipFile(typ_zip) as z:
        for info in z.infolist():
            low = info.filename.lower()
            if low.endswith("/typst.exe"):
                with z.open(info) as src, (runtime / "typst.exe").open("wb") as dst:
                    shutil.copyfileobj(src, dst)
            elif low.endswith("/license"):
                with z.open(info) as src, (lic / "Typst-LICENSE.txt").open("wb") as dst:
                    shutil.copyfileobj(src, dst)
            elif low.endswith("/notice"):
                with z.open(info) as src, (lic / "Typst-NOTICE.txt").open("wb") as dst:
                    shutil.copyfileobj(src, dst)

    # 7) 完整许可文本（字体 OFL、上游 MIT、Python PSF、成品使用说明）
    for name in ("LICENSE", "THIRD-PARTY-NOTICES.md"):
        copy_file(REPO / name, lic / name)
    copy_file(up / "LICENSE", lic / "Qiushi-Downloader-LICENSE.txt")
    copy_file(REPO / "packaging" / "licenses" / "OFL-1.1-SourceHanSerif.txt", lic / "OFL-1.1-SourceHanSerif.txt")
    copy_file(runtime / "LICENSE.txt", lic / "Python-LICENSE.txt")
    copy_file(REPO / "packaging" / "README-USER.txt", STAGE / "使用说明.txt")

    # 8) 原生启动器
    csc = Path(os.environ.get("QIUSHI_CSC", r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"))
    if not csc.is_file():
        raise SystemExit("找不到 .NET Framework 4.x 的 csc.exe，可用 QIUSHI_CSC 指定。")
    run([
        str(csc), "/nologo", "/target:winexe", "/optimize+", "/platform:x64", "/codepage:65001",
        "/r:System.Windows.Forms.dll", f"/win32icon:{REPO / 'packaging' / 'assets' / 'qiushi.ico'}",
        f"/win32manifest:{REPO / 'packaging' / 'launcher' / 'app.manifest'}",
        f"/out:{STAGE / 'qiushi.exe'}", str(REPO / "packaging" / "launcher" / "QiushiLauncher.cs"),
    ])
    print(f"运行目录就绪：{STAGE}（{sum(p.stat().st_size for p in STAGE.rglob('*') if p.is_file()) / 1048576:.1f} MiB）", flush=True)


def zip_dir(src: Path, arc_root: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()
    files = sorted(p for p in src.rglob("*") if p.is_file())
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in files:
            z.write(p, f"{arc_root}/{p.relative_to(src).as_posix()}")
    print(f"打包 {dest.name}（{len(files)} 个文件，{dest.stat().st_size / 1048576:.1f} MiB）", flush=True)


def build_portable() -> Path:
    print("== 便携版 ZIP ==", flush=True)
    parent = DIST / "portable-stage"
    safe_reset(parent)
    shutil.copytree(STAGE, PORTABLE_ROOT)
    (PORTABLE_ROOT / "portable.flag").write_text("portable\r\n", encoding="ascii")
    dest = RELEASE / f"QiushiReader-Portable-{__version__}.zip"
    zip_dir(PORTABLE_ROOT, "QiushiReader", dest)
    return dest


def build_fonts() -> Path:
    print("== 独立字体 ZIP ==", flush=True)
    temp = DIST / "fonts-stage"
    safe_reset(temp)
    for name in FONT_SHA256:
        copy_file(REPO / "fonts" / name, temp / name)
    copy_file(REPO / "packaging" / "licenses" / "OFL-1.1-SourceHanSerif.txt", temp / "OFL.txt")
    copy_file(REPO / "packaging" / "FONTS-README.txt", temp / "安装说明.txt")
    dest = RELEASE / f"QiushiReader-Fonts-{__version__}.zip"
    zip_dir(temp, "QiushiReader-Fonts", dest)
    shutil.rmtree(temp)
    return dest


def build_installer() -> Path:
    print("== 安装版 Setup.exe ==", flush=True)
    candidates = [os.environ.get("QIUSHI_ISCC"), shutil.which("ISCC.exe"), shutil.which("iscc"),
                  str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe"),
                  r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"]
    iscc = next((c for c in candidates if c and Path(c).is_file()), None)
    if not iscc:
        raise SystemExit("找不到 Inno Setup 6（ISCC.exe）。请安装 Inno Setup 6，或用 QIUSHI_ISCC 指定。")
    expected = RELEASE / f"QiushiReader-Setup-{__version__}.exe"
    if expected.exists():
        expected.unlink()
    p = run([str(iscc), "/Qp", f"/DMyAppVersion={__version__}", str(REPO / "packaging" / "installer" / "qiushi.iss")])
    if not expected.is_file():
        raise SystemExit("Inno Setup 没有产出预期文件：" + str(expected))
    print(f"安装器就绪：{expected.name}（{expected.stat().st_size / 1048576:.1f} MiB）", flush=True)
    return expected


def write_checksums() -> Path:
    lines = []
    for name in sorted(p.name for p in RELEASE.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt"):
        lines.append(f"{sha256(RELEASE / name)}  {name}")
    out = RELEASE / "SHA256SUMS.txt"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage-only", action="store_true", help="只组装运行目录，不打包、不压缩")
    ap.add_argument("--no-portable", action="store_true")
    ap.add_argument("--no-fonts", action="store_true")
    ap.add_argument("--no-installer", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    build_bundle()
    if a.stage_only:
        return
    safe_reset(RELEASE)
    if not a.no_portable:
        build_portable()
    if not a.no_fonts:
        build_fonts()
    if not a.no_installer:
        build_installer()
    sums = write_checksums()
    print("== 发布文件 ==")
    for p in sorted(RELEASE.iterdir()):
        print(f"  {p.name}  {p.stat().st_size} bytes")
    print(sums.read_text(encoding="utf-8"))
    print(f"完成，用时 {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
