# -*- coding: utf-8 -*-
"""图片真实格式探测、规范化与旧缓存自愈。

网页不会总按文件后缀返回图片：.jpg 路径里可能是 PNG。排版前统一交给 Pillow
按内容识别并转换成后缀、实际编码、尺寸三者一致的文件。无需外部程序。
"""
from __future__ import annotations

import io
from pathlib import Path
from typing import Callable, NamedTuple
from urllib.parse import urlparse

from PIL import Image, ImageOps  # noqa: F401  (ImageOps 保留给调用方按需使用)


class ImageAssetError(ValueError):
    """图片缺失、损坏或无法转换为可排版格式。"""


class NormalizedImage(NamedTuple):
    data: bytes
    ext: str          # ".jpg" 或 ".png"
    width: int
    height: int
    format: str       # "JPEG" 或 "PNG"，与保存后的真实内容一致
    converted: bool   # 是否改写了编码（False 表示原始字节可直接保留）


def normalize_image(data: bytes, source: str = "image") -> NormalizedImage:
    """返回可安全排版的 JPEG/PNG 字节。

    JPEG RGB、PNG RGB/RGBA 原样保留；其余模式/格式转换。带透明通道的非 PNG
    图片铺白底后存为 JPEG。错误信息只列来源，不包含图片的二进制内容。
    """
    if not data:
        raise ImageAssetError("图片为空：%s" % source)
    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt = (im.format or "").upper()
            mode = im.mode
            im.load()
            width, height = im.size
            if width <= 0 or height <= 0:
                raise ImageAssetError("图片尺寸无效：%s" % source)

            # 1) 原字节已经兼容：不重编码，避免无谓的 JPEG 损失。
            if fmt == "JPEG" and mode == "RGB":
                return NormalizedImage(data, ".jpg", width, height, "JPEG", False)
            if fmt == "PNG" and mode in ("RGB", "RGBA"):
                return NormalizedImage(data, ".png", width, height, "PNG", False)

            out = io.BytesIO()
            # 2) PNG 的调色板、灰度、灰度+透明等：无损转成稳定 RGB(A) PNG。
            if fmt == "PNG":
                has_alpha = mode in ("RGBA", "LA", "PA") or "transparency" in im.info
                converted = im.convert("RGBA" if has_alpha else "RGB")
                converted.save(out, format="PNG", optimize=False)
                return NormalizedImage(out.getvalue(), ".png", width, height, "PNG", True)

            # 3) 其它格式：带透明的铺白底转 JPEG，不透明的转 RGB 后存 JPEG。
            #    （PNG 已在上面单独处理；这里包括 WebP/GIF/BMP/TIFF/AVIF 等。）
            has_alpha = mode in ("RGBA", "LA", "PA", "RGBa", "LAa") or "transparency" in im.info
            if has_alpha:
                rgba = im.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.getchannel("A"))
                rgb = background
            else:
                rgb = im.convert("RGB")
            rgb.save(out, format="JPEG", quality=95, subsampling=0, optimize=True)
            return NormalizedImage(out.getvalue(), ".jpg", width, height, "JPEG", True)
    except ImageAssetError:
        raise
    except Exception as exc:  # Pillow 对损坏文件会抛多种异常
        raise ImageAssetError("无法解码图片（%s）：%s" % (type(exc).__name__, source)) from exc


def _alternatives(path: Path) -> list[Path]:
    """同一路径的其它常见后缀。用于修复“文件已转换但 JSON 后缀没更新”的中断现场。"""
    return [path.with_suffix(ext) for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")
            if path.with_suffix(ext) != path]


def _store(path: Path, norm: NormalizedImage) -> Path:
    """按规范化后缀落盘，返回最终路径；必要时删除旧的错误后缀文件。"""
    target = path.with_suffix(norm.ext)
    old_bytes = path.read_bytes() if path.exists() else None
    if target != path:
        target.write_bytes(norm.data)
        if path.exists():
            path.unlink()
    elif norm.converted or old_bytes != norm.data:
        target.write_bytes(norm.data)
    return target


def repair_issue_images(issue: dict, base: str | Path, *, strict: bool = True,
                        log: Callable[[str], None] = print) -> dict:
    """就地修正 issue 的封面与正文图片，返回 {"checked","converted","fixed"}。

    strict=True 时只要有一幅缺失/损坏就抛 ImageAssetError（先处理其余图片，
    尽量给出全部问题）。strict=False 仅记录并继续，适合交互抓取。
    """
    base = Path(base)
    meta = issue.setdefault("issue", {})
    items: list[tuple[dict | None, str, dict | None]] = []
    if meta.get("cover"):
        items.append((None, str(meta["cover"]), None))
    for art in issue.get("articles", []):
        for block in art.get("blocks", []):
            if block.get("t") == "img" and block.get("src"):
                items.append((art, str(block["src"]), block))

    stats = {"checked": 0, "converted": 0, "fixed": 0}
    errors: list[str] = []
    for art, rel, block in items:
        stats["checked"] += 1
        path = base / rel
        candidates = ([path] if path.is_file() else []) + [p for p in _alternatives(path) if p.is_file()]
        if not candidates:
            errors.append("缺失：%s" % rel)
            continue
        actual = candidates[0]
        try:
            raw = actual.read_bytes()
            norm = normalize_image(raw, actual.name)
            final = _store(actual, norm)
            new_rel = final.relative_to(base).as_posix()
            if block is not None:
                metadata_changed = (block.get("src") != new_rel or block.get("w") != norm.width
                                    or block.get("h") != norm.height)
            else:
                metadata_changed = meta.get("cover") != new_rel
            changed = norm.converted or final != actual or metadata_changed
            if changed:
                stats["fixed"] += 1
            if norm.converted or final != actual:
                stats["converted"] += 1
            if block is not None:
                block["src"], block["w"], block["h"] = new_rel, norm.width, norm.height
            else:
                meta["cover"] = new_rel
            if changed:
                log("  图片规范化：%s → %s（%dx%d %s）" % (rel, new_rel, norm.width, norm.height, norm.format))
        except (OSError, ImageAssetError) as exc:
            errors.append("%s（%s）" % (rel, type(exc).__name__ if isinstance(exc, OSError) else "无法解码"))
    if errors and strict:
        raise ImageAssetError("图片检查未通过：\n  - " + "\n  - ".join(errors))
    if errors:
        for message in errors:
            log("  !! 图片问题：" + message)
    return stats


def validate_issue_images(issue: dict, base: str | Path) -> list[str]:
    """只读预检：不修改文件。返回问题列表；空列表表示可以直接排版。

    验收以磁盘上实际文件的真实内容为准（扩展名、编码、尺寸须全部匹配）。
    """
    base = Path(base)
    problems: list[str] = []
    meta = issue.get("issue", {})
    entries: list[tuple[str, dict | None]] = []
    if meta.get("cover"):
        entries.append((str(meta["cover"]), None))
    for art in issue.get("articles", []):
        for block in art.get("blocks", []):
            if block.get("t") == "img" and block.get("src"):
                entries.append((str(block["src"]), block))
    for rel, block in entries:
        path = base / rel
        if not path.is_file():
            problems.append("缺少图片文件：%s" % rel)
            continue
        try:
            with Image.open(path) as im:
                fmt, mode, (w, h) = (im.format or "").upper(), im.mode, im.size
                im.load()
            ext = path.suffix.lower()
            good_ext = ext in (".jpg", ".jpeg") and fmt == "JPEG" or ext == ".png" and fmt == "PNG"
            if not good_ext:
                problems.append("图片后缀与真实格式不符：%s（实际 %s，应为 %s）" % (rel, fmt or "未知", ".png" if fmt == "PNG" else ".jpg"))
            elif not ((fmt == "JPEG" and mode == "RGB") or (fmt == "PNG" and mode in ("RGB", "RGBA"))):
                problems.append("图片编码尚需规范化：%s（%s %s）" % (rel, fmt, mode))
            if w <= 0 or h <= 0:
                problems.append("图片尺寸无效：%s（%dx%d）" % (rel, w, h))
            if block is not None and (block.get("w") != w or block.get("h") != h):
                problems.append("图片记录尺寸与文件不符：%s（记录 %sx%s，实际 %dx%d）" %
                                (rel, block.get("w"), block.get("h"), w, h))
        except Exception as exc:
            problems.append("无法读取图片：%s（%s）" % (rel, type(exc).__name__))
    return problems


def source_name(url: str) -> str:
    """仅用于日志的短文件名。"""
    return Path(urlparse(url).path).name or url[:80]
