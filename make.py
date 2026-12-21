# -*- coding: utf-8 -*-
"""一条命令出书：抓取 → 结构化 → Typst 排版 → PDF。

用法：
    python make.py                      # 最新一期
    python make.py --issue 20           # 2026 年第 20 期（自动定位目录页）
    python make.py --year 2025 --issue 3
    python make.py --issue 20 --force   # 忽略已缓存的 JSON，重新抓取

产物：
    issue-YYYY-NN.json / img/YYYY-NN/   中间数据
    book-YYYY-NN.pdf                    成书（同时复制到 输出目录）
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
from paths import output_dir
OUT_DIR = output_dir()

TYPST_CANDIDATES = [
    shutil.which("typst") or "",
    r"C:\Users\Administrator\AppData\Local\Microsoft\WinGet\Packages"
    r"\Typst.Typst_Microsoft.Winget.Source_8wekyb3d8bbwe"
    r"\typst-x86_64-pc-windows-msvc\typst.exe",
]


def typst() -> str:
    for c in TYPST_CANDIDATES:
        if c and Path(c).exists():
            return c
    sys.exit("找不到 typst，可先 winget install --id Typst.Typst -e")


def run(cmd: list[str]) -> None:
    print("$", " ".join(str(c) for c in cmd))
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode:
        sys.exit("command failed: %s" % cmd[0])


def issue_tag(year: int, no: int) -> str:
    """中间文件统一用 YYYY-NN，避免不同期号共用一份缓存。"""
    if not year or not no:
        raise SystemExit("无法识别目标年份/期号，未写入任何文件")
    return "%d-%02d" % (int(year), int(no))


def read_issue_meta(path: Path) -> dict | None:
    """读取缓存的期号元数据；文件不存在或损坏时返回 None。"""
    try:
        issue = json.loads(path.read_text(encoding="utf-8"))["issue"]
        return {"year": int(issue["year"]), "no": int(issue["no"])}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def resolve_target(a: argparse.Namespace) -> dict:
    """只做目录页定位，不下载正文和图片，先拿到真实年份/期号。"""
    import extract  # 延迟导入：仅在需要探明期号时才加载抓取依赖
    args = argparse.Namespace(year=a.year, issue=a.issue, url=a.url, repo=None)
    _, info = extract.resolve_issue(args)
    try:
        return {"year": int(info["year"]), "no": int(info["no"])}
    except (KeyError, TypeError, ValueError):
        raise SystemExit("无法从目录页识别年份/期号，未写入任何文件")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int)
    ap.add_argument("--issue", type=int)
    ap.add_argument("--url", help="直接给目录页 URL")
    ap.add_argument("--force", action="store_true", help="忽略缓存，重新抓取")
    ap.add_argument("--out", help="PDF 输出目录（默认 ./output）")
    a = ap.parse_args(argv)
    global OUT_DIR
    if a.out:
        OUT_DIR = output_dir(a.out)

    # URL 或省略年份/期号时，先解析出真实期号，再决定所有中间文件的名称。
    # 不能拿"运行时的最新一期"给指定期号命名，否则会串期并污染缓存。
    if a.url or not (a.year and a.issue):
        target = resolve_target(a)
    else:
        target = {"year": a.year, "no": a.issue}
    tag = issue_tag(target["year"], target["no"])

    js = ROOT / ("issue-%s.json" % tag)
    cached = read_issue_meta(js)
    # 旧版本可能把 A 期存进了 B 期的文件名；元数据不匹配就重新抓取。
    if not a.force and cached == target:
        print("复用缓存：%s（%d年第%d期）" % (js.name, target["year"], target["no"]))
    else:
        cmd = [sys.executable, "extract.py", "--imgdir", "img/%s" % tag,
               "--out", js.name]
        if a.url:
            cmd += ["--url", a.url]
        else:
            cmd += ["--year", str(target["year"]), "--issue", str(target["no"])]
        run(cmd)
        actual = read_issue_meta(js)
        if actual != target:
            raise SystemExit("抓取结果的期号与目标不一致：期望 %s，实际 %s；未生成 PDF"
                             % (tag, actual or "无法读取"))

    typ = ROOT / ("book-%s.typ" % tag)
    pdf = ROOT / ("book-%s.pdf" % tag)
    run([sys.executable, "build.py", js.name, typ.name])
    run([typst(), "compile", typ.name, pdf.name, "--font-path", "fonts"])

    meta = json.loads(js.read_text(encoding="utf-8"))["issue"]
    name = "求是%d年第%d期-精排版.pdf" % (meta["year"], meta["no"])
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(pdf, OUT_DIR / name)
    print("\n完成：%s" % (OUT_DIR / name))
    print("      %d 篇 / %d 幅图 / 元数据 %s" %
          (meta["n_articles"], meta.get("n_images", 0), meta["publish"]))


if __name__ == "__main__":
    main()
