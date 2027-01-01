# 第三方声明 / Third-Party Notices

本项目（qiushi-book / 求是精排）自身代码以 MIT 许可发布，见 [LICENSE](LICENSE)。

从 **v0.3.0** 起，GitHub Releases 提供的 Windows 成品（安装版、便携版）为了开箱即用，
**随包分发**下列第三方组件与字体。它们仍分别归各自作者所有，并适用各自的许可；
成品目录的 `licenses\` 和 `runtime\Lib\site-packages\*.dist-info\` 内附有相应许可文本。
从 Git 仓库直接克隆的源码不包含这些二进制或字体，需按 README 的开发方式自行准备。

---

## 1. XHSecurity/Qiushi-Downloader（发行包内置，MIT）

- 仓库：https://github.com/XHSecurity/Qiushi-Downloader
- 发行包锁定提交：`3a2afd38cd2d11c01a7cbe662474f324217ca5f3`
- 许可：MIT（文件末尾附有一段关于内容版权的说明，因此 GitHub 识别为 "Other / NOASSERTION"）
- 版权：Copyright (c) 2026 求是刊读下载器 作者

### 用到了什么

只用到它的**「期号发现」**能力：给定年份，列出该年的期号与每期目录页 URL。

| 本项目文件 | 调用 |
|---|---|
| `extract.py` | `from scraper import registry` → `registry.get("qstheory")` → `list_year_pages()` / `list_issues()` |
| `web/list_issues.py` | 同上，为网页版下拉框提供年份/期号列表 |

正文抓取、段落/图注/小标题结构化、Typst 排版、网页服务**均为本项目自行实现**，不含上游代码。
发行包只复制上游的 `scraper.py`、`models.py` 与 `LICENSE`（置于 `vendor\Qiushi-Downloader\`），
并在 `licenses\Qiushi-Downloader-LICENSE.txt` 附上完整 MIT 文本：

```
MIT License

Copyright (c) 2026 求是刊读下载器 作者

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 2. Qiushi Serif（发行包内置的字体，SIL OFL 1.1 衍生作品）

- 上游：Adobe Source Han Serif SC（思源宋体简体中文）可变字体 Version 2.003
  https://github.com/adobe-fonts/source-han-serif
- 版权（取自字体 name 表）：`Copyright 2017-2024 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'.`
- 许可：SIL Open Font License, Version 1.1；全文见
  [`packaging/licenses/OFL-1.1-SourceHanSerif.txt`](packaging/licenses/OFL-1.1-SourceHanSerif.txt)
  与发行包的 `licenses\OFL-1.1-SourceHanSerif.txt`。

`make_fonts.py` 用 fontTools 把可变字体实例化为 Regular、Bold 两个静态字重，
并改名为 **Qiushi Serif**（避开保留字体名 “Source”），文件为
`QiushiSerif-Regular.ttf`、`QiushiSerif-Bold.ttf`。它们不是 Adobe 官方发布的独立字体。

OFL 允许免费使用、研究、修改、复制、合并、发布和再分发（包括随软件一同分发及嵌入文档），
但须保留版权与许可声明；修改后的字体不得继续使用保留字体名，且字体本身不得单独出售。
本项目的字体只随软件免费提供，并在安装目录的 `licenses\`、独立字体包的 `OFL.txt`
中随附完整许可。源码仓库出于体积考虑不提交这两个约 34 MiB 的字体文件，由构建时按哈希校验后放入发行包。

---

## 3. Typst（发行包内置的排版引擎，Apache-2.0）

- https://github.com/typst/typst
- 发行包版本：v0.15.1（官方 `typst-x86_64-pc-windows-msvc`）
- 许可：Apache License 2.0；官方 `LICENSE` 与 `NOTICE` 随包放在
  `licenses\Typst-LICENSE.txt`、`licenses\Typst-NOTICE.txt`（`runtime\typst.exe` 为其原样二进制）。
- 源码运行时不分发 Typst，只调用使用者本机安装的 `typst` 命令。

---

## 4. Python 与发行包内的 Python 依赖

### 4.1 Python 解释器（发行包内置）

- Python 3.14.3 x64 embeddable package，版权归 Python Software Foundation 及贡献者所有，
  适用 PSF License Agreement Version 2；许可见发行包 `licenses\Python-LICENSE.txt`
  与 `runtime\LICENSE.txt`。https://www.python.org/

### 4.2 成品使用的 wheel（发行包内置到 `runtime\Lib\site-packages`）

| 包 | 发行包锁定版本 | 许可 | 用途 |
|---|---|---|---|
| requests | 2.32.3 | Apache-2.0 | HTTP |
| beautifulsoup4 | 4.15.0 | MIT | HTML 解析 |
| soupsieve | 3.0.4 | MIT | BeautifulSoup 选择器 |
| lxml | 6.0.2 | BSD-3-Clause | HTML 解析后端 |
| Pillow | 13.0.0 | MIT-CMU / HPND | 封面与文章图片处理 |
| python-docx | 1.1.2 | MIT | 生成可编辑 Word 文档（OOXML） |
| certifi | 2026.10.23 | MPL-2.0 | CA 根证书 |
| charset-normalizer | 3.4.6 | MIT | HTTP 字符集检测 |
| idna | 3.20 | BSD-3-Clause | 国际化域名 |
| urllib3 | 2.6.3 | MIT | HTTP 传输 |
| typing-extensions | 4.16.0 | PSF-2.0 | 类型标注运行时 |

各包的版权与完整许可文本保留在对应的 `*.dist-info\` 目录及 wheel 内 `licenses` 子目录中。
上述清单与 `packaging/runtime-requirements.txt` 一致，构建时只安装预编译 wheel。

### 4.3 仅开发时使用，不进入发行包

| 包 | 许可 | 说明 |
|---|---|---|
| fonttools | MIT | 开发者重建静态字重（`make_fonts.py`） |
| brotli | MIT | fonttools 可选依赖 |
| pymupdf（可选） | AGPL-3.0 | 仅本地自检脚本，不参与分发；若要嵌入对外服务请自行评估 AGPL 或改用其他库 |

HTML 源码树中可能仍按开发者文档列出或安装它们，但 Windows 发行包不包含 fonttools、brotli、pymupdf。

---

## 5. 内容版权（重要）

本项目**只提供工具**，不包含也不随 Releases 分发《求是》任何一期的文章正文、图片或成书 PDF
（仓库本地开发时产生的 `issue*.json`、`book*.pdf`、`book*.docx` 等均不入库）。

- 抓取到的文章、图片版权归**求是杂志社 / 求是网**所有；
- 生成的 PDF、Word 文档仅供**个人学习、研究、离线阅读**，不得再分发、不得商用；
- 请遵守目标站点的 robots.txt 与服务条款，控制抓取频率；
- 本项目与求是杂志社、求是网**无任何隶属或授权关系**，非官方工具。
