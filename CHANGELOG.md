# 更新记录

本项目遵循语义化版本；每个版本的 GitHub Release 页面也附有说明。

## [v0.4.0] - 2027-01-01

在精排 PDF 之外，现在可以一键同时得到一份**真正可编辑的 Word 文档**。仍然不需要本机安装 Python、Typst、字体或 Git；仅生成 Word 时连排版引擎 Typst 也不需要。

### 新增

- **原生可编辑 Word（.docx）**：
  - 新增 `build_docx.py`，把同一份结构化期刊数据排成 A4 Word：封面、目录和正文分为三节；目录是可点击的站内超链接，标题使用 Word 内置「标题 1 / 标题 2」样式，可在导航窗格跳转；正文从第 1 页起编页码。
  - 正文为 Word 原生段落，可逐段选中、改写、复制；正文宋体小四、首行缩进两字符、1.5 倍行距，小标题、作者、图注与引用使用对应样式。图片真实嵌入文档并受页面宽高约束，图注紧跟图片；原生文字表格重建为 Word 表格并设置表头跨页重复，统计图表仍按原始图片保留。
  - `.docx` 不是 PDF/图片改名，也不依赖 Microsoft Office 或 WPS 来生成；但查看与继续编辑需要用户本机有 Word、WPS 或其他兼容软件。Word 版是语义重排，不承诺与 PDF 逐页同版式。
- **网页与命令行双格式输出**：
  - 工作台新增输出格式：`PDF + Word`（默认）、`仅 PDF`、`仅 Word 可编辑版`；完成页对不同格式分别提供下载。命令行新增 `python make.py --issue 24 --format both|pdf|word`（`docx` 同 `word`）。
  - 两种格式独立生成、分别保留结果。一种失败时任务显示「部分完成」，已成功的另一种仍可下载；仅 Word 模式不调用或检查 Typst。
  - 下载路由分别返回 `.pdf` 与 `.docx` 对应的 MIME 类型、文件名；历史任务快照也能列出两种成品。
- **图片真实内容校验与缓存自愈（`imagekit.py`）**：
  - 抓取后按真实字节识别 JPEG / PNG / WebP / GIF 等格式，不再只信 URL 后缀。JPEG RGB、RGBA PNG 等兼容文件保持原样；调色板 PNG、透明图等会规范化为稳定的 RGB 输出，修正记录尺寸并更新缓存 JSON。
  - 后缀与真实编码不符（例如伪装的 PNG）或缓存元数据陈旧时自动纠正，不必用户手动删缓存；图片缺失、空文件或无法解码时，明确报告期号、文章与源文件名，不输出损坏文档。
  - PDF 与 Word 构建前都会验证；Word 侧按实际内容读取并嵌入图片。
- **打包版同步升级**：版本 `0.4.0`；内置 `python-docx 1.1.2` 及其依赖（锁定在 `packaging/runtime-requirements.txt`），仍只从官方预编译 wheel 安装。网页环境栏会检查 Word 生成环境；发行包名、安装脚本、启动器版本、用户说明与第三方许可均已更新。

### 修复与调试记录

这一版在发布前用真实 Word 引擎对生成的 `.docx` 做了解剖核验，并逐段对照源数据。下面两项不是“以后计划”，而是调试中发现并已修复的缺陷；对应回归测试已纳入 `tests/test_dual.py`。

- **中文首行缩进“样式继承”导致居中元素整体右偏**：
  - 现象：PDF 版面正常，但 Word／WPS 中封面、目录标题、文章标题、图片与署名并非真正居中，而是整体向右偏移；按页面坐标测量约 26–27pt。
  - 根因：为了让正文首行缩进两字，Normal 样式写入了中文字符单位 `w:firstLineChars="200"`。派生样式和居中段落虽然在 python-docx 中把 `first_line_indent` 设为 0，却仍继承或残留 `firstLineChars`，Word 因而对标题、图片等也应用首行缩进。仅改 `firstLine` 不够，必须同时把字符单位属性清零。
  - 修复：统一通过底层 OOXML 设置 `w:firstLineChars`，同时兼容样式对象与段落对象的不同 XML 入口；派生样式及居中、图片、署名等段落显式清零，正文 Normal 保留两字符缩进。重新由 Word 导出并逐项核对居中标题、封面行、图片与署名的位置。
- **图片后直接接正文时，可能漏掉紧邻的段落**：
  - 现象：自动审计一份真实成书的段落数量时，发现某篇文章比源数据少一段，且恰好是开篇第一张图片后的第一段；PDF 中该段存在，只有 Word 未写入，因此不能单靠最终 PDF 或文件“能打开”判断成功。
  - 根因：处理图片块时假定下一块必定是图注，无条件跳过一块。多数文章确实是“图片→图注”，但该篇是“图片→正文”，跳过图注的逻辑便误吞了正文。
  - 修复：仅当下一块的类型确实是 `cap`（图注）时才一并处理；若下一块是正文则正常进入下一轮写入。修复后重新生成并用源 JSON 逐段核对正文，缺失段落消除；回归测试覆盖“图片后没有图注”的版式。
- **图片真实编码与记录后缀／尺寸不一致**：抓取链接与实际返回格式可能不符（如实际 WebP／PNG 却记录成别的后缀），或图片元数据陈旧，导致排版或嵌入失败。新增 `imagekit.py` 按真实字节识别并规范化，必要时转换后写回上下文与尺寸信息；旧缓存会自动修复，不要求用户手工清空。缺图、空文件与不可解码图片则在生成前明确报错。

### 变更

- `requirements.txt` 新增 `python-docx>=1.1.2`；`.gitignore` 忽略根目录生成的 `*.docx`。
- 重写 `README.md`：普通用户的下载与三步使用放在最前，源码、测试、打包与许可放在后面并去掉重复说明；同步更新 `packaging/README.md` / `packaging/README-USER.txt`，明确 PDF 用内置 Qiushi Serif，Word 版使用 Windows 常见宋体、黑体、楷体，无需额外安装字体包，并如实说明可编辑范围与版式限制。
- `THIRD-PARTY-NOTICES.md` 增列 python-docx 1.1.2（MIT）及其 wheel 依赖；文档内容声明改为同时涵盖生成的 PDF 与 Word。

### 验证结果

- 自动化：`python -X utf8 -m unittest discover -s tests -v` **46 项全部通过**（重建发行包后复跑，约 3.4 秒）。新增 `tests/test_dual.py` 覆盖图片保留/转换/自愈/报错、真实 `.docx` 生成与重开（标题样式、内嵌图、图片后段落不丢失）、仅 Word 不调用 Typst、格式归一化、PDF 失败仍保留 Word、双 MIME 下载；打包契约测试验证组装目录实际含 `build_docx.py`、`imagekit.py` 且隔离的内嵌 Python 可导入 `docx 1.1.2`。
- 发行包构建：`python packaging/build_windows.py` 成功（运行目录约 166.8 MiB）。`dist/release/` 生成并校验：
  - `QiushiReader-Portable-0.4.0.zip`：84,504,381 bytes（约 80.6 MiB）
  - `QiushiReader-Setup-0.4.0.exe`：60,107,153 bytes（约 57.3 MiB）
  - `QiushiReader-Fonts-0.4.0.zip`：36,154,671 bytes（约 34.5 MiB）
- 打包版实际成品：用 `dist/qiushi-reader/runtime/python.exe`（内嵌 Python 3.14.3 + python-docx 1.1.2）直接运行组装目录内的 `build_docx.py` 处理真实第 2027-01 期缓存，生成 4,760,439 bytes 的 Word；独立重开核验 **20 篇文章 / 26 幅原配图 + 封面共 27 个内嵌媒体 / 430 个段落 / 20 条目录书签链接 / 64 个标题段落 / 3 节**，正文页脚有 `PAGE` 域、目录为内部超链接；对照源数据逐段审计，正文无遗漏。另用 Word 引擎导出 PDF 复核中文版式，用 WPS Writer 实际打开并渲染确认共 **109 页**：封面、目录、本期导读、正文分页、图表页与页码显示正常，段落与样式均为原生内容。
- 打包版服务联调：用该内嵌运行时启动最终组装目录的 `web.app`，`/api/health` 返回 `version=0.4.0`、`mode=portable`、`packaged=true`、`word_available=true`、`missing=[]`；通过真实 HTTP `POST /api/build` 选 `format=both`，任务从 PDF 与 Word 同时生成至 `done`，再从 `/api/download` 实际下载两份文件，验证 PDF 以 `%PDF-` 开头、Word 以 ZIP/OOXML 的 `PK` 魔数开头，大小分别为 5,861,884 与 4,760,439 bytes。
- 三份发行附件已生成并校验：`QiushiReader-Setup-0.4.0.exe`、`QiushiReader-Portable-0.4.0.zip`、`QiushiReader-Fonts-0.4.0.zip` 的 SHA-256 记录在 `dist/release/SHA256SUMS.txt`，与 GitHub Release 的 `SHA256SUMS.txt` 一致。
- 最终双格式样例保存在本机 `output/求是2027年第1期-精排版.pdf` 与 `output/求是2027年第1期-可编辑版.docx`。

### 升级说明

- **Windows 用户**：安装 v0.4.0 即可，旧版本地缓存（包括曾因后缀有问题的图片）会自动修复或重新获取。生成的 `.docx` 用 Word / WPS 双击打开即可编辑；如果打开后版式被本机字体替换影响，可在 Word 中替换为本机喜欢的正文字体，或安装可选 Qiushi Serif 字体包用于其他文档。
- **源码用户**：拉取后运行 `pip install -r requirements.txt` 安装 `python-docx`；只生成 PDF 的旧命令保持兼容，默认现在会同时生成 PDF 与 Word。需要 PDF 时仍须有 Typst 0.13+。
- v0.4.0 发行文件已通过自动化、成品渲染与打包版服务联调；安装包、便携包、可选字体包与校验文件均已作为 GitHub Release 附件发布。普通用户直接下载，无需先安装旧版；源码用户保留原有 PDF 用法，默认额外生成 Word。

## [v0.3.0] - 2026-12-21

Windows 用户现在可以把它当作普通软件直接安装使用：下载安装包、双击、在浏览器里选一期，不再需要自己配置 Python、Typst、字体、Git 或命令行。源码开发方式保持不变。

### 新增

- **Windows 一键安装包 / 免安装便携包**：
  - 主推当前用户安装版 `QiushiReader-Setup-0.3.0.exe`（约 57.2 MiB），无需管理员权限，从开始菜单或桌面启动，可在 Windows“设置 → 应用”卸载；PDF 输出到「文档\求是出品」，缓存和日志在 `%LOCALAPPDATA%\qiushi-reader`，升级/卸载不拿程序目录当数据盘。
  - 便携版 `QiushiReader-Portable-0.3.0.zip`（约 80.3 MiB）解压即用，数据、输出、日志都在解压目录内，可整体移动；展开运行目录约 165.3 MiB。
  - 新增原生 `qiushi.exe` 启动器：无黑色控制台窗口，启动内置服务并自动打开工作台；如果已有实例在运行，直接打开已有页面，不重复起服务；组件缺失时用中文指出并引导看日志/重新安装。
- **字体真正随排版成品提供**：内置 `Qiushi Serif Regular/Bold` 两个字重（由思源宋体 SC VF 2.003 实例化并改名，OFL 1.1）。最终用户不用跑 `make_fonts.py`，也不用把字体装进系统即可出书。另提供可选的 `QiushiReader-Fonts-0.3.0.zip`（约 34.5 MiB），仅给需要在 Word 等其他软件使用该字的人。
- **内置可复现的完整运行环境**：打包版固定 Python 3.14.3（官方 embeddable）+ Typst 0.15.1 + requests 2.32.3 / beautifulsoup4 4.15.0 / soupsieve 3.0.4 / lxml 6.0.2 / Pillow 13.0.0 / certifi 2026.10.23 / charset-normalizer 3.4.6 / idna 3.20 / urllib3 2.6.3 / typing-extensions 4.16.0。下载的运行时核对 SHA-256；Python 包只从 wheel 安装，不把开发机的 fonttools、brotli、PyMuPDF、pip 缓存或已装包塞给用户；嵌入 Python 使用白名单 `._pth` 与用户 site-packages 隔离。
- **公开构建与合规文件**：新增 `packaging/build_windows.py`、启动器与安装脚本、用户/字体安装说明、`version.py`、`packaging/README.md`、`tests/test_packaging.py`，以及 Release 附件 `SHA256SUMS.txt`。发行包内附 Typst/Python 等完整许可文本；`THIRD-PARTY-NOTICES.md` 更新为如实说明 Windows 成品随包分发上游 Qiushi-Downloader（MIT，固定提交 `3a2afd38cd2d11c01a7cbe662474f324217ca5f3`，源码仓库仍不提交）及 Qiushi Serif 的 OFL 修改声明。

### 变更

- **路径解析统一到 `paths.py`**：源码、便携版、安装版都能定位工作目录、字体、Typst、上游组件与输出目录。打包模式不依赖仓库路径、不写只读程序目录，也不会误用构建机的源码目录；`web/app.py`、`make.py`、`extract.py`、`build.py` 可直接在可变工作目录运行（封面比例也改为相对 JSON 所在目录读取）。
- **本地网页服务适配桌面使用**：页脚显示版本和运行模式（安装版/便携版/源码）；环境缺失提示区分打包版与源码；日志可重定向到数据目录；“退出求是”先终止任务子进程树再优雅关闭，取消任务不再留下孤儿进程；用实际产品健康信息和 `server.json` 识别运行中实例，端口冲突时复用正确地址。
- README 把“普通用户直接下载安装”放在最前，源码运行/构建/FAQ 单独说明；网页标题副标题更新为内置 Qiushi Serif。
- 仓库新增忽略项 `.build/`、`dist/`；字体、文章、图片、PDF 与 Release 二进制均不进 Git 历史。

### 修复

- **命令行指定期号时串期**：`python make.py --issue 23` 以前先用"运行时最新一期"给缓存命名；若最新一期不是 23，会把 23 期正文写进最新一期的文件名，之后请求最新一期还会直接复用错缓存。
  - 现在先解析目标期号的真实年份/期号，所有中间文件统一按 `YYYY-NN` 命名，抓取时显式传入目标年份和期号。
  - 复用缓存前核对 JSON 内的 `issue.year` / `issue.no`；旧版本遗留的错名缓存会被识别并重新抓取，不再输出错期成书。
  - `--url`、省略年份、省略期号同样先解析真实期号；抓取结果与目标不一致时直接报错且不生成 PDF。
- **非 UTF-8 Windows 终端下测试编码失败**：测试统一为 Python 子进程设置 `PYTHONUTF8=1`，不再受控制台 GBK 默认编码影响；进程内的命令行测试捕获中文进度输出，避免英文 Windows 的 cp1252 管道报错。新增 3 项命令行期号/缓存回归测试。

### 验证结果

- Windows + Python 3.14.3：`python -X utf8 -m unittest discover -s tests`，**31 项全部通过**（无外部再设 `PYTHONUTF8`）；覆盖原有命令行/版式回归、套件编码修复，以及新增的版本/依赖锁定、路径模式、启动器隔离、许可随包、字体与运行时完整性检查。
- 公开仓库全新克隆后实测：`--issue 23` 生成正确的第 23 期 PDF（23 篇 / 23 幅图）；旧版错名缓存存在时运行 `--year 2026 --issue 24` 会重新抓取并生成第 24 期（21 篇 / 26 幅图）；随后重复运行 `--issue 23` 与 `--url` 均正确复用对应缓存。
- 打包实测：运行目录约 165.3 MiB；最终产物 `QiushiReader-Setup-0.3.0.exe` 约 57.2 MiB、`QiushiReader-Portable-0.3.0.zip` 约 80.3 MiB、`QiushiReader-Fonts-0.3.0.zip` 约 34.5 MiB；各文件精确字节数与 SHA-256 记录在 Release 的 `SHA256SUMS.txt`。
- **成品端到端实测**（最终安装包构建）：便携 ZIP 解压到含中文和空格的临时目录后，实际启动 `qiushi.exe`，`/api/health` 返回 `version=0.3.0`、`mode=portable`、`fonts_ok=true`、`missing=[]`；通过网页服务生成 2026 年第 24 期，21 篇文章 / 26 幅图片来源 / 最终 PDF 12,816,441 bytes；独立用 PyMuPDF 核验为 **122 页**、45 条书签，嵌入字体为 `QiushiSerif-Regular`、`QiushiSerif-Bold`（另有图注楷体），封面期号正确。再次双击只复用同一服务（仍只有 1 个后台服务进程），点退出后服务、启动器与子进程全部结束。
- 安装版：`QiushiReader-Setup-0.3.0.exe` 以 `/VERYSILENT` 安装到隔离临时目录，退出码 0，所需运行库/字体/上游/许可/卸载器齐全且无 `portable.flag`；真实运行安装版启动器，`mode=installed`、`missing=[]`，再次成功生成同名 12.2 MB 成品 PDF，完成日志不再把未安装可选 PyMuPDF 的页数写成“0 页”。静默卸载退出码 0，安装目录与 `%LOCALAPPDATA%\qiushi-reader` 被清理、卸载注册项不存在，未遗留后台进程。测试产生的临时目录、测试输出与空目录均已清理，未把抓取内容写入仓库或发布包。

### 升级说明

- 普通用户：到 [Releases](https://github.com/ZenXialai/qiushi-book/releases/tag/v0.3.0) 下载安装包或便携包即可，不需要先装旧版或任何运行环境。旧版源码/命令行用法不变。
- 自定义过源码环境的开发者可继续使用原方式；需要重新生成发行包时按 `packaging/README.md` 操作。Windows 成品目前未做 Authenticode 代码签名，首次下载可能出现 SmartScreen 未知发布者提示。

## [v0.2.0] - 2026-12-19

排版观感的一次调整：正文行距更松，页码统一移到页脚右侧。只改版式与文档，抓取逻辑、命令行参数和网页版用法均未改动。

### 变更

- **正文行距放宽**（`5d4e199`）
  - `build.py` 中 `LEAD` 由 `1.00em` 调整为 `1.15em`。
  - 25.5pt 正文实测基线间距由 44.1pt 增至 47.9pt（约 +8.6%），每页由约 29 行变为约 27 行。
  - 段落之间仍不额外留白，段间距随行距等比放大，段落只靠首行缩进两字区分。
  - 以 2026 年第 21 期为例，成书由 112 页变为 120 页。
- **页码移到页脚右侧**（`867be94`）
  - 目录页的罗马数字页码、正文的阿拉伯数字页码均由 `align(center)` 改为 `align(right)`。
  - 目录页比正文右边距少 6pt，页脚内补 `h(6pt)`，两者数字右缘统一对齐到正文右边距 128pt（x = 1024pt）。
  - 字号、颜色和垂直位置不变；封面、扉页、版权尾页仍不显示页码。
- **文档同步**
  - `README.md` 的版式说明更新为「行距 1.15em」「页脚靠右页码」。
  - 新增本 `CHANGELOG.md`。

### 验证结果

| 期号 | 页数 | 篇数 | 图数 | 备注 |
|---|---:|---:|---:|---|
| 2026 年第 21 期 | 120 | 20 | 25 | 相对 v0.1.0 由 112 页增至 120 页（行距变化） |
| 2026 年第 22 期 | 125 | 22 | 25 | |
| 2026 年第 23 期 | 124 | 23 | 23 | |

- 逐页检查三份成品 PDF：除不显示页码的页面外，每个页码的右缘均为 x = 1024pt。
- 11 项冒烟测试在 `PYTHONUTF8=1` 下全部通过（Windows 控制台的 GBK 编码问题为既有环境现象，与本次改动无关）。

### 升级说明

- 无需修改命令或配置，重新生成即可得到新版式：`python make.py --year 2026 --issue 23`。
- 已缓存的 `issue-YYYY-NN.json` 可直接复用，不需要重新抓取；已有的 PDF 不会被自动改写，需要重新运行上述命令。
- 生成的 PDF、正文 JSON 与图片属于受版权保护的内容，不随仓库分发。

## [v0.1.0] - 2026-11-03

首个公开版本。

- 抓取 → 结构化 → Typst 排版 → PDF 全流程（`make.py`），支持 `--year` / `--issue` / `--url` 换期。
- 本地网页版：`web/start.bat` 启动，选年份、期号后生成、查看进度并下载。
- 3:4 平板版面（1152×1536 pt）：封面、扉页、编辑说明、点线目录、篇名页眉、页脚页码、楷体图注与 PDF 书签。
- 思源宋体静态实例生成脚本、README 使用说明、冒烟测试与 GitHub Actions CI。
- MIT 许可与第三方声明（上游 Qiushi-Downloader、思源宋体、Typst 等）。

[v0.4.0]: https://github.com/ZenXialai/qiushi-book/releases/tag/v0.4.0
[v0.3.0]: https://github.com/ZenXialai/qiushi-book/releases/tag/v0.3.0
[v0.2.0]: https://github.com/ZenXialai/qiushi-book/releases/tag/v0.2.0
[v0.1.0]: https://github.com/ZenXialai/qiushi-book/releases/tag/v0.1.0
