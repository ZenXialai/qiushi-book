# 求是精排

[![CI](https://github.com/ZenXialai/qiushi-book/actions/workflows/ci.yml/badge.svg)](https://github.com/ZenXialai/qiushi-book/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Release](https://img.shields.io/github/v/release/ZenXialai/qiushi-book)](https://github.com/ZenXialai/qiushi-book/releases/latest)

把[求是网](http://www.qstheory.cn)上的一期《求是》重新排成两份成品：一份适合平板阅读的 **3:4 精排 PDF**，一份可在 Microsoft Word / WPS 中逐段修改的 **原生可编辑 Word**。附带本地网页工作台：选年份、期号和输出格式，点一下生成。

![求是精排 PDF：封面](docs/cover.png)
![求是精排 PDF：目录](docs/toc.png)

> 截图仅示范版式；文章标题与图片版权归求是杂志社／求是网，不在本仓库内。

## 下载与使用

### 选择安装包

Windows 10/11 x64 用户不需要安装 Python、Typst、字体或 Git。到 [Releases](https://github.com/ZenXialai/qiushi-book/releases/latest) 下载：

| 安装包 | 适合场景 | 使用方式 |
|---|---|---|
| **QiushiReader-Setup-0.4.0.exe**（推荐） | 日常使用 | 双击安装，当前用户安装，无需管理员权限。从开始菜单或桌面打开「求是精排」，成品保存在「文档\求是出品」。可在 Windows“设置 → 应用”中卸载。 |
| **QiushiReader-Portable-0.4.0.zip** | 免安装、放 U 盘 | 完整解压后运行目录中的 `qiushi.exe`。成品在 `output\`，缓存和日志在 `data\`，整个目录可以搬移。不要只复制 exe。 |
| **QiushiReader-Fonts-0.4.0.zip**（可选） | 想在 Word 等其他软件中使用这套字体 | 安装 Qiushi Serif Regular/Bold 到系统。**生成 PDF 或 Word 都不需要它**：PDF 已内嵌字体，Word 使用常见的宋体、黑体、楷体。 |

安装包已内置固定版本的 Python、Typst、python-docx、Qiushi Serif 与运行依赖。生成 **PDF** 不需要本机有 Office；生成 **Word** 也不需要 Office，但查看和编辑 `.docx` 仍需你机器上有 Word、WPS 或其他兼容软件，本项目不附带 Office。首次生成需要联网抓取公开文章和图片，之后可离线阅读或编辑。

安装版日志在 `%LOCALAPPDATA%\qiushi-reader\logs`，便携版在 `data\logs`。更详细的操作说明见安装包内的 `使用说明.txt`。

> 当前 Windows 安装包与便携包**未做代码签名**，SmartScreen 可能提示“未知发布者”；请只从本项目 Releases 下载，并用附带的 `SHA256SUMS.txt` 校验。可点“更多信息 → 仍要运行”。

### 三步生成文档

1. 启动「求是精排」，浏览器自动打开本地工作台。
2. 选择年份和期号（或选“最新一期”），选择输出格式：`PDF + Word`（默认）、`仅 PDF` 或 `仅 Word`。
3. 点「开始生成」。进度和日志实时显示，完成后每个成功的格式各有独立下载按钮；成品也会自动保存到输出目录。

两种格式独立生成：一种失败时任务显示“部分完成”，另一种成功的文件仍可下载。仅生成 Word 不检查也不调用 Typst。完成后点界面上的「退出求是」即可停止本地服务。

## 输出成品与能力

### PDF 精排

用 Typst 重新排版，不是把网页打印成 A4。成品为 1152×1536 pt（3:4）的阅读版式：

- **完整书刊结构**：封面 → 扉页 → 编辑说明 → 目录（点线连接、真实页码、可点击）→ 正文（每篇另起一页）→ 版权页。
- **中文字体与细节**：内嵌 Qiushi Serif（思源宋体 SC 的 OFL 静态衍生字重）Regular/Bold；正文 25.5pt、行距 1.15em、首行缩进两字、两端对齐，配楷体图注。
- **版式**：栏目红标、标题下压红细线、页眉“刊名／篇名”、页脚右侧页码；图片浮动到页底，图注紧随其后；分节号居中。
- **导航**：PDF 大纲含每篇一级书签和每个小节二级书签。
- **内容**：按段落、小标题、分节号、图片、图注、表格等结构重建，兼容各期栏目差异。

### Word 可编辑版

由 python-docx 直接生成标准 `.docx`，不是大图 PDF、不是 PDF 改后缀，也不需要 Office 自动化。默认 A4，使用 Windows 常见字体：

- **原生可编辑**：封面、目录、扉页、正文、小标题都是 Word 原生段落、标题样式或域，可选中改写、复制粘贴；图片为真实嵌入的图片；正文小标题可在导航窗格跳转。
- **版式随 Word 重排**：正文宋体小四、首行缩进两字、1.5 倍行距；小标题、作者、图注和引用各有样式。封面、目录与正文分节，目录是内部超链接，正文从第 1 页起用 `PAGE` 域编页码。
- **图文与表格**：图片按比例约束在页面内，图注紧跟图片；原生文字表格重建为 Word 表格，表头跨页重复；统计图表保留为原图。

### 共同特性与已知限制

两种格式共用同一份抓取和结构化数据，不必重复下载；网页和命令行都能任选格式。

- 抓取依赖求是网现有页面结构，站点改版需调整 `extract.py`。
- 栏目名（深度调研、求是专访等）依赖版式特征识别，个别期可能漏标。
- 纯图片的统计图表不能还原成可编辑数据；Word 只重建正文中的原生文字表格。
- Word 是语义重排：编辑能力完整，但不承诺与 PDF 逐页同版式；分页、字体替代和图片位置可能随本机 Word/WPS 版本或后续编辑变化。
- 请轻量抓取，不要给目标站点添麻烦；输出内容的使用范围见文末声明。

各版本新增、修复、调试过程与验证数据见 [CHANGELOG.md](CHANGELOG.md)。

## 从源码运行

### 环境要求

| 组件 | 要求 |
|---|---|
| Python | 3.10 或更高 |
| Python 依赖 | `pip install -r requirements.txt`（含 `python-docx>=1.1.2`） |
| Typst | 0.13+；`winget install --id Typst.Typst -e`，或从 Typst Release 下载。仅生成 Word 不需要。 |
| XHSecurity/Qiushi-Downloader | 提供期号与目录发现。开发者自行克隆；发行包已附带锁定的三个文件。 |
| 思源宋体 SC 可变字体 | 仅重建 Qiushi Serif 字重时需要；发行包已内置。 |

```bash
git clone https://github.com/ZenXialai/qiushi-book.git
cd qiushi-book
pip install -r requirements.txt

# 期号发现依赖：正式发行包已附带，源码需自行准备
git clone https://github.com/XHSecurity/Qiushi-Downloader vendor/Qiushi-Downloader
git -C vendor/Qiushi-Downloader checkout 3a2afd38cd2d11c01a7cbe662474f324217ca5f3

# 从本机已安装的思源宋体 SC VF 生成 Regular/Bold 到 fonts/
python make_fonts.py
```

如果上游仓库放在其他位置，可设置环境变量 `QIUSHI_REPO=D:\path\to\Qiushi-Downloader`。`fonts/` 不入库；需要自行运行 Typst 时先生成字体，或手动指定其他可用字体路径。只想要现成软件的用户直接使用上面的安装包即可。

### 启动网页工作台

```bash
cd web
start.bat          # Windows；也可以直接运行 python app.py
```

默认打开 <http://127.0.0.1:8720/>，端口被占用时会自动寻找空闲端口，实际地址打印在窗口里；也可 `python app.py --port 9000`。`start.bat` 使用 UTF-8 代码页，界面支持实时查看进度和日志、取消任务、防止同一期重复开任务；完成后可分别下载 PDF 与 Word。部分格式失败时成功文件仍保存在输出目录。

### 命令行使用

```bash
python make.py                                  # 最新一期，默认同时生成 PDF 与 Word
python make.py --issue 20                       # 2026 年第 20 期，自动查目录页
python make.py --year 2025 --issue 3
python make.py --url https://www.qstheory.cn/20261015/<id>/c.html
python make.py --issue 20 --out D:\books --force
python make.py --issue 20 --format both         # both（默认）/ pdf / word
python make.py --issue 20 --format word         # 仅 Word，不调用 Typst
```

图片在排版前按真实内容检查和规范化：错误后缀、伪装成 PNG 的 WebP、错误的记录尺寸等会自愈并写回缓存；缺图或文件损坏会报告具体文章和图片，不输出损坏文档。旧缓存中后缀或记录尺寸有误的图片，重新运行会自动修复。

也可以分步执行：

```bash
python extract.py --issue 20 --imgdir img/2026-20 --out issue-2026-20.json
python build.py issue-2026-20.json book-2026-20.typ
typst compile book-2026-20.typ book-2026-20.pdf --font-path fonts
python build_docx.py issue-2026-20.json book-2026-20.docx
```

## 项目结构

```text
qiushi-book/
├─ extract.py         求是网抓取并结构化为 issue.json（段落/图注/小标题/图片）
├─ imagekit.py        图片真实格式识别、规范化、缓存自愈与只读预检
├─ build.py           issue.json → Typst 精排源文件
├─ build_docx.py      issue.json → 原生可编辑 Word（OOXML）
├─ make.py            一键抓取 → 图片规范化 → PDF 和/或 Word
├─ make_fonts.py      从思源宋体 SC VF 生成 Qiushi Serif 静态字重
├─ paths.py           上游仓库、输出目录、字体与运行时路径解析
├─ version.py         版本号唯一来源
├─ requirements.txt   源码运行依赖；packaging/runtime-requirements.txt 为发行包锁定依赖
├─ tests/             无网络冒烟、双格式、图片与打包契约测试（fixture 为合成样例）
├─ packaging/
│  ├─ build_windows.py  下载并校验固定版本运行时、组装、打包、生成 SHA256
│  ├─ launcher/        C# 原生启动器与 manifest
│  ├─ installer/       Inno Setup 安装脚本
│  ├─ licenses/        OFL、MIT、Apache 等发行许可全文
│  ├─ assets/          应用图标
│  └─ README*.txt      软件内使用说明、字体安装说明与发布检查清单
├─ web/
│  ├─ app.py           本地 HTTP 服务、任务状态与下载路由
│  ├─ index.html       单页工作台
│  ├─ list_issues.py   调用上游获知年份与期号
│  └─ start.bat        Windows 启动脚本
├─ docs/               README 版式截图
├─ CHANGELOG.md        更新、调试与验证记录
├─ THIRD-PARTY-NOTICES.md  第三方许可与声明
└─ .github/workflows/  持续集成
```

运行与打包生成的文章、图片、缓存、字体（`fonts/`）、`output/`、`.build/`、`dist/` 等均不提交到 Git；仓库不包含任何一期杂志内容或发行二进制。

## 开发、测试与打包

### 运行测试

```bash
python -m unittest discover -s tests -v
```

在 Windows + Python 3.14.3 下实测 **46 项全部通过**。测试不联网，也不需要上游仓库或真实字体，覆盖：

- 语法与交叉引用、启动脚本编码和禁止写死开发机路径；仓库不提交文章、图片、PDF、字体。
- 命令行指定期号时的缓存命名、错名缓存不复用、`--url` 等回归。
- PDF 与 Word 双格式：仅 Word 不调用 Typst；PDF 失败仍保留 Word；下载 MIME、文件名与独立结果；生成的 Word 可被 python-docx 重开，包含真实段落、标题样式和内嵌图片，图片后的正文不丢失。
- 图片按真实字节识别、保留兼容格式、规范化不兼容格式、尺寸回写与缓存自愈；缺图或损坏给出明确错误。
- Typst 排版 fixture；本机有 Typst 时顺带真编译。
- 打包契约：版本与依赖锁定、第三方许可随包、启动器环境隔离、安装/便携路径不串、组装目录中的内置 Python 可导入字库并可运行 Word 生成。

CI（`.github/workflows/ci.yml`）在 Ubuntu、Windows 与多个 Python 版本上运行测试，并有 Typst 真实编译作业。

### 构建 Windows 安装包

需要 Windows 10/11 x64、Python 3.10+、[Inno Setup 6](https://jrsoftware.org/isinfo.php)（`winget install --id JRSoftware.InnoSetup -e`）、本机已安装思源宋体 SC VF（或提供 `--font-regular` / `--font-bold`），以及 `vendor/Qiushi-Downloader` 中锁定的上游提交。

```powershell
python make_fonts.py
python packaging/build_windows.py --installer
```

首次构建从 Python、Typst 官方来源下载固定运行时并核对 SHA-256；Python 包只从官方预编译 wheel 安装，不把构建机的虚拟环境、pip 缓存或开发依赖带入成品。加 `--installer` 才会构建安装程序；输出全部写入 `dist/release/`，包括安装版、便携版、可选字体包和 `SHA256SUMS.txt`。完整打包结构、字体及上游许可、发布检查见 [packaging/README.md](packaging/README.md)。

## 常见问题

**普通用户需要安装 Python、Typst、字体或 Office 吗？**
不需要安装 Python、Typst 或字体。要查看或编辑生成的 Word，需要本机有 Word、WPS 等兼容软件；生成文档不需要 Office。

**安装版／便携版提示组件缺失。**
启动器、运行库、字体和上游组件必须保持发行包目录结构，不能只移动 `qiushi.exe`。重新安装或完整解压便携包；安装版日志在 `%LOCALAPPDATA%\qiushi-reader\logs`，便携版在 `data\logs`。

**下载时提示未知发布者。**
0.4.0 尚未做代码签名，可点“更多信息 → 仍要运行”；请从本项目 Releases 下载并核对 `SHA256SUMS.txt`。

**网页打不开或 8720 端口被占用。**
`app.py` 会自动换空闲端口，看启动窗口打印的实际地址；也可 `python app.py --port 9000`。

**命令行中文乱码。**
`start.bat` 已设置 UTF-8；手动运行时可在 PowerShell 中先执行 `chcp 65001`，或使用 `python -X utf8 ...`。

**只想要 Word，但提示缺少 Typst／字体。**
`python make.py --format word` 或网页选择“仅 Word”即可；它只需要 Python 和 `python-docx`。要同时生成 PDF，则还需 Typst 和 Qiushi Serif，按“从源码运行”准备。

**正文很细、像发丝体。**
Typst 用了系统可变字体的默认细字重。运行 `python make_fonts.py` 生成 `fonts/` 中的 Regular/Bold，再让 Typst 使用 `--font-path fonts`。

**提示找不到 Qiushi-Downloader。**
把它克隆到 `vendor/Qiushi-Downloader` 或设置 `QIUSHI_REPO`。抓取报错或抓到 0 篇通常是站点结构调整，需要更新 `extract.py` 中识别文章链接、时间或栏目的规则。

**生成的 Word 与 PDF 的页码、分页不同。**
这是两种独立版式。PDF 固定 3:4 版式；Word 使用本机字体并按页面重排，可自由编辑，之后分页也会随修改变化。

**中途想停止或取消。**
网页点“取消”只结束当前任务；点「退出求是」关闭本地服务。命令行按 `Ctrl+C`。已生成的文件可保留，也可清理后重新生成。

## 许可与声明

### 开源许可与第三方组件

本项目代码采用 [MIT](LICENSE)，版权行 `Copyright (c) 2026 ZenXialai`。自 0.3.0 起的 Windows 发行包随包附带 Qiushi-Downloader 的期号发现文件（MIT，固定提交）、由思源宋体 SC VF 2.003 实例化并改名的 Qiushi Serif Regular/Bold（OFL 1.1 衍生字体）及相关许可全文，以及 Typst、Python、python-docx 和各依赖的许可。本仓库源码不提交上游代码或字体；第三方版权与义务详见 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) 和发行包 `licenses/`。字体修改声明同时随可选字体包和主发行包提供。

### 内容版权与免责声明

本项目与求是杂志社、求是网没有任何隶属或授权关系，是**非官方工具**，只提供排版工具，不包含《求是》任何一期的文章、图片或成书成品。抓取内容的版权归求是杂志社／求是网所有，生成的 PDF 与 Word 仅供个人学习、研究和离线阅读；不得再分发、不得商用。请遵守目标网站的 robots.txt、服务条款和适用法律，并控制访问频率。使用本项目产生的后果由使用者自负。

### 致谢

- [XHSecurity/Qiushi-Downloader](https://github.com/XHSecurity/Qiushi-Downloader)：期号与目录发现。
- [Typst](https://github.com/typst/typst)：精排 PDF 引擎。
- [Adobe Source Han Serif](https://github.com/adobe-fonts/source-han-serif) 与 [python-docx](https://github.com/python-openxml/python-docx)：中文字体来源与可编辑 Word 生成。
