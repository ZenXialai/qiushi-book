# 更新记录

本项目遵循语义化版本；每个版本的 GitHub Release 页面也附有说明。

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

[v0.3.0]: https://github.com/ZenXialai/qiushi-book/releases/tag/v0.3.0
[v0.2.0]: https://github.com/ZenXialai/qiushi-book/releases/tag/v0.2.0
[v0.1.0]: https://github.com/ZenXialai/qiushi-book/releases/tag/v0.1.0
