"""路径解析：源码运行与打包运行时共用。

源码模式下，一切仍以仓库目录为根，原有命令和习惯不变。
打包模式（由 Windows 启动器设置 QIUSHI_BUNDLE_DIR）下，程序目录只读使用，
可变数据放在 QIUSHI_DATA_DIR / QIUSHI_WORK_DIR，输出放在 QIUSHI_OUT。
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def bundle_dir() -> Path | None:
    """打包后的程序根目录；源码运行时为 None。"""
    value = os.environ.get("QIUSHI_BUNDLE_DIR")
    return Path(value).resolve() if value else None


def is_packaged() -> bool:
    return bundle_dir() is not None


def mode() -> str:
    bundle = bundle_dir()
    if bundle is not None:
        forced = os.environ.get("QIUSHI_MODE")
        if forced in ("portable", "installed"):
            return forced
        return "portable" if (bundle / "portable.flag").is_file() else "installed"
    return "source"


def _user_data_dir() -> Path:
    """安装版的每用户数据目录：程序目录只读，升级/卸载不丢数据。"""
    base = os.environ.get("LOCALAPPDATA")
    return (Path(base) if base else Path.home() / "AppData" / "Local") / "qiushi-reader"


def data_dir() -> Path:
    """可变数据根目录（日志、服务状态、工作缓存）。"""
    if os.environ.get("QIUSHI_DATA_DIR"):
        p = Path(os.environ["QIUSHI_DATA_DIR"])
    elif bundle_dir() is not None and mode() == "portable":
        p = bundle_dir() / "data"
    elif bundle_dir() is not None:
        p = _user_data_dir()
    else:
        p = ROOT
    p.mkdir(parents=True, exist_ok=True)
    return p


def work_dir() -> Path:
    """抓取与排版的中间文件目录（也作为子进程的当前目录）。"""
    if os.environ.get("QIUSHI_WORK_DIR"):
        p = Path(os.environ["QIUSHI_WORK_DIR"])
    elif is_packaged():
        p = data_dir() / "work"
    else:
        p = ROOT
    p.mkdir(parents=True, exist_ok=True)
    return p


def find_repo(explicit: str | None = None) -> Path:
    cands: list[Path] = []
    if explicit:
        cands.append(Path(explicit))
    if os.environ.get("QIUSHI_REPO"):
        cands.append(Path(os.environ["QIUSHI_REPO"]))
    bundle = bundle_dir()
    if bundle is not None:
        cands.append(bundle / "vendor" / "Qiushi-Downloader")
    else:
        cands += [
            ROOT / "Qiushi-Downloader",
            ROOT / "vendor" / "Qiushi-Downloader",
            ROOT.parent / "Qiushi-Downloader",
        ]
    for c in cands:
        if (c / "scraper.py").exists():
            return c.resolve()
    if is_packaged():
        raise SystemExit("安装包中的 Qiushi-Downloader 组件缺失或损坏，请重新安装求是精排。\n")
    raise SystemExit(
        "找不到 Qiushi-Downloader 仓库（本项目只借用它的期号发现能力）。\n"
        "请克隆到本项目目录下：\n"
        "    git clone https://github.com/XHSecurity/Qiushi-Downloader "
        "vendor/Qiushi-Downloader\n"
        "或用环境变量指定：set QIUSHI_REPO=D:\\path\\to\\Qiushi-Downloader\n"
    )


def output_dir(explicit: str | None = None) -> Path:
    if explicit:
        p = explicit
    elif os.environ.get("QIUSHI_OUT"):
        p = os.environ["QIUSHI_OUT"]
    elif is_packaged():
        if mode() == "portable":
            p = bundle_dir() / "output"
        else:
            # 安装版正常由启动器把 QIUSHI_OUT 指到「文档\求是出品」。
            # 无启动器直接调用时仍用数据目录下的 output，保证可写。
            p = data_dir() / "output"
    else:
        p = ROOT / "output"
    p = Path(p)
    p.mkdir(parents=True, exist_ok=True)
    return p


def font_dir() -> Path:
    """排版使用的字重目录：优先包内自带字体。"""
    if os.environ.get("QIUSHI_FONT_DIR"):
        return Path(os.environ["QIUSHI_FONT_DIR"])
    bundle = bundle_dir()
    if bundle is not None:
        return bundle / "fonts"
    return ROOT / "fonts"


def font_files() -> list[Path]:
    d = font_dir()
    return [d / "QiushiSerif-Regular.ttf", d / "QiushiSerif-Bold.ttf"]


def fonts_ok() -> bool:
    return all(f.is_file() and f.stat().st_size > 0 for f in font_files())


def find_typst() -> str:
    """查找 Typst：环境变量 → 包内 → PATH → 本机 WinGet 包目录。"""
    cands: list[str] = []
    if os.environ.get("QIUSHI_TYPST"):
        cands.append(os.environ["QIUSHI_TYPST"])
    bundle = bundle_dir()
    if bundle is not None:
        cands.append(str(bundle / "runtime" / "typst.exe"))
    found = shutil.which("typst")
    if found:
        cands.append(found)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        packages = Path(local) / "Microsoft" / "WinGet" / "Packages"
        cands += [str(p) for p in packages.glob("Typst.Typst_*/*/typst.exe")]
    for c in cands:
        if c and Path(c).is_file():
            return c
    return ""


def font_vf() -> Path:
    """找一个思源宋体可变字体（VF）作为静态实例的来源。"""
    cands: list[Path] = []
    if os.environ.get("QIUSHI_VF"):
        cands.append(Path(os.environ["QIUSHI_VF"]))
    local = os.environ.get("LOCALAPPDATA")
    win = os.environ.get("WINDIR", r"C:\Windows")
    if local:
        cands.append(Path(local) / "Microsoft/Windows/Fonts/SourceHanSerifSC-VF.ttf")
        cands.append(Path(local) / "Microsoft/Windows/Fonts/SourceHanSerifCN-VF.ttf")
    cands += [
        Path(win) / "Fonts/NotoSerifSC-VF.ttf",
        Path(win) / "Fonts/SourceHanSerifSC-VF.ttf",
        Path("/usr/share/fonts/opentype/source-han-serif/SourceHanSerifSC-VF.otf"),
        Path("/System/Library/Fonts/SourceHanSerifSC-VF.ttc"),
    ]
    for c in cands:
        if c.exists():
            return c
    raise SystemExit(
        "找不到思源宋体可变字体（SourceHanSerif*VF）。\n"
        "请安装思源宋体，或用 QIUSHI_VF 指向 .ttf/.otf 文件。\n"
    )
