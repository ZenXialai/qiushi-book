# -*- coding: utf-8 -*-
"""一条命令出书：抓取 → 图片规范化 → PDF 精排版 / Word 可编辑版。

用法：
    python make.py                      # 最新一期
    python make.py --issue 20           # 2026 年第 20 期（自动定位目录页）
    python make.py --year 2025 --issue 3
    python make.py --issue 20 --force   # 忽略已缓存的 JSON，重新抓取并规范化图片
    python make.py --issue 20 --format pdf      # 只要精排 PDF
    python make.py --issue 20 --format word     # 只要可编辑 Word（无需 Typst）
    python make.py --issue 20 --format both     # 两种都生成（默认）

产物：
    issue-YYYY-NN.json / img/YYYY-NN/   中间数据
    book-YYYY-NN.pdf / book-YYYY-NN.docx 成书（同时复制到 输出目录）
    两种格式相互独立：一种失败不会删除另一种已经生成的文件。
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
from paths import find_typst, font_dir, output_dir, work_dir
from imagekit import ImageAssetError, repair_issue_images


LABELS = {"pdf": "PDF 精排版", "docx": "Word 可编辑版"}


def typst() -> str:
    exe = find_typst()
    if not exe:
        sys.exit("找不到 typst，可先 winget install --id Typst.Typst -e")
    return exe


def run(cmd: list[str]) -> None:
    print("$", " ".join(str(c) for c in cmd))
    r = subprocess.run(cmd, cwd=work_dir())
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


def normalize_formats(value: str | None) -> list[str]:
    key = (value or "both").strip().lower()
    if key in ("both", "all"):
        return ["pdf", "docx"]
    if key == "word":
        return ["docx"]
    if key in ("pdf", "docx"):
        return [key]
    raise SystemExit("不支持的输出格式：%s（可选 pdf / word / both）" % value)


def prepare_images(js: Path) -> dict:
    """在排版前自愈旧缓存：修正扩展名/编码/尺寸，原子地回写 JSON。"""
    try:
        issue = json.loads(js.read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit("无法读取缓存 %s：%s；可加 --force 重新抓取" % (js.name, exc))
    try:
        stats = repair_issue_images(issue, js.parent, strict=True, log=print)
    except ImageAssetError as exc:
        raise SystemExit("%s\n可加 --force 重新抓取该期；未覆盖已有成书。" % exc)
    tmp = js.with_suffix(js.suffix + ".tmp")
    tmp.write_text(json.dumps(issue, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(js)
    if stats["fixed"]:
        print("图片自愈完成：检查 %d 幅，修正 %d 幅" % (stats["checked"], stats["fixed"]))
    return issue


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
    ap.add_argument("--format", "--formats", dest="format", choices=("both", "pdf", "docx", "word"),
                    default="both", help="生成 PDF / Word / 两种（默认 both；word 即 docx）")
    ap.add_argument("--out", help="成书输出目录（默认 ./output，PDF 与 Word 同目录）")
    a = ap.parse_args(argv)
    formats = normalize_formats(a.format)
    out_dir = output_dir(a.out)
    work = work_dir()

    # URL 或省略年份/期号时，先解析出真实期号，再决定所有中间文件的名称。
    # 不能拿"运行时的最新一期"给指定期号命名，否则会串期并污染缓存。
    if a.url or not (a.year and a.issue):
        target = resolve_target(a)
    else:
        target = {"year": a.year, "no": a.issue}
    tag = issue_tag(target["year"], target["no"])

    js = work / ("issue-%s.json" % tag)
    cached = read_issue_meta(js)
    # 旧版本可能把 A 期存进了 B 期的文件名；元数据不匹配就重新抓取。
    if not a.force and cached == target:
        print("复用缓存：%s（%d年第%d期）" % (js.name, target["year"], target["no"]))
    else:
        cmd = [sys.executable, str(ROOT / "extract.py"), "--imgdir", "img/%s" % tag,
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

    issue = prepare_images(js)
    meta = issue["issue"]
    out_dir.mkdir(parents=True, exist_ok=True)
    done: list[tuple[str, Path]] = []
    failed: list[tuple[str, str]] = []

    for kind in formats:
        try:
            if kind == "pdf":
                typ = work / ("book-%s.typ" % tag)
                artifact = work / ("book-%s.pdf" % tag)
                run([sys.executable, str(ROOT / "build.py"), js.name, typ.name])
                run([typst(), "compile", typ.name, artifact.name, "--font-path", str(font_dir())])
                name = "求是%d年第%d期-精排版.pdf" % (meta["year"], meta["no"])
            else:
                artifact = work / ("book-%s.docx" % tag)
                run([sys.executable, str(ROOT / "build_docx.py"), js.name, artifact.name])
                name = "求是%d年第%d期-可编辑版.docx" % (meta["year"], meta["no"])
            target = out_dir / name
            try:
                shutil.copyfile(artifact, target)
            except PermissionError:
                raise RuntimeError("无法写入 %s：文件可能正被 Word/PDF 阅读器占用，请关闭后重试" % target)
            if not target.is_file() or target.stat().st_size == 0:
                raise RuntimeError("排版脚本没有生成有效的 %s" % artifact.name)
            done.append((kind, target))
        except SystemExit as exc:
            failed.append((kind, str(exc)))
        except Exception as exc:  # 一种格式失败不能阻断另一种
            failed.append((kind, "%s: %s" % (type(exc).__name__, exc)))

    if done:
        print("\n完成：")
        for kind, target in done:
            print("  [%s] %s（%.1f KB）" % (LABELS[kind], target, target.stat().st_size / 1024))
        print("      %s 篇 / %s 幅图 / 元数据 %s" %
              (meta.get("n_articles", len(issue.get("articles", []))), meta.get("n_images", "—"),
               meta.get("publish", "—")))
    if failed:
        print("\n以下格式未生成（其余已生成的文件保留）：", file=sys.stderr)
        for kind, message in failed:
            print("  [%s] %s" % (LABELS[kind], message), file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
