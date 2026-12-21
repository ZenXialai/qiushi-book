# 《求是》精排版 PDF 生成器

[![CI](https://github.com/ZenXialai/qiushi-book/actions/workflows/ci.yml/badge.svg)](https://github.com/ZenXialai/qiushi-book/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Release](https://img.shields.io/github/v/release/ZenXialai/qiushi-book)](https://github.com/ZenXialai/qiushi-book/releases/latest)

把 [求是网](http://www.qstheory.cn) 上某期《求是》抓下来，排成**一本真正的书**：封面、扉页、点线目录、页眉页脚、楷体图注，输出 3:4 的平板尺寸 PDF。附一个本地网页界面，选年份/期号点一下就能拿书。

![封面](docs/cover.png)
![目录](docs/toc.png)

> 截图仅示范版式；上面的文章标题与图片版权归求是杂志社/求是网，不在本仓库内。

## 直接使用（Windows 10/11 x64）

不想装 Python、Typst、字体或 Git？到 [Releases](https://github.com/ZenXialai/qiushi-book/releases/latest) 下载成品即可：

| 下载 | 适合谁 | 怎么用 |
|---|---|---|
| **QiushiReader-Setup-0.3.0.exe**（推荐） | 普通用户 | 双击安装（当前用户安装，**无需管理员权限**）→ 双击桌面「求是精排」→ 浏览器自动打开工作台 → 选年份/期号生成。PDF 保存在「文档\求是出品」。在 Windows 设置→应用里可正常卸载。 |
| **QiushiReader-Portable-0.3.0.zip** | 想免安装、放 U 盘 | **完整解压**后运行目录里的 `qiushi.exe`；结果在 `output\`，缓存和日志在 `data\`，整个目录可整体搬走。 |
| **QiushiReader-Fonts-0.3.0.zip**（可选） | 想让 Word 等其他软件也用这套字 | 成品排版已内置 Qiushi Serif，**不装也能出书**；只为其他软件使用才安装字体包。 |

成品已内置 Python 3.14.3 运行环境、Typst 0.15.1、Qiushi Serif Regular/Bold 与全部运行依赖，**不需要命令行，也不需要本机安装任何环境**。首次生成只需联网抓取当期公开文章/图片，之后离线阅读 PDF。安装版日志在 `%LOCALAPPDATA%\qiushi-reader\logs`，便携版在 `data\logs`；启动后不要只复制 `qiushi.exe` 到别处。更详细步骤见发行包内的「使用说明.txt」。

> 当前 Windows 成品**尚未做代码签名**，从网络下载时 SmartScreen 可能显示“未知发布者”，可点“更多信息 → 仍要运行”。每个发行包都可用发布页的 `SHA256SUMS.txt` 校验。

## 它解决什么

网上的"下载器"大多是把网页 `printToPdf` 一下——A4 网页样、没有目录页码、图注丢失、每期版式不一。这个项目把内容**结构化**（段落 / 小标题 / 分节号 / 图 / 图注 / 表格），再用 [Typst](https://typst.app) 重新排版成书：

- **页面** 1152×1536 pt（3:4），平板上满屏阅读，不是 A4
- **字体** Qiushi Serif（思源宋体 SC 的 OFL 静态衍生字重）Regular/Bold，正文 25.5pt、行距 1.15em（约 47.9pt）、首行缩进 2 字、两端对齐
- **结构** 封面 → 扉页 → 编辑说明 → 目录（点线 + 真实页码）→ 正文（每篇起新页）→ 版权页
- **细节** 栏目红标、标题下压红细线、页眉「刊名 / 篇名」、页脚靠右页码（与正文右边距对齐）、图片浮动到页底且图注紧随、楷体图注、分节号居中
- **导航** PDF 大纲：每篇一级书签、每个小节二级书签

各版本的改动与实测数据见 [CHANGELOG.md](CHANGELOG.md)。

## 源码运行 / 开发环境要求

| 依赖 | 说明 |
|---|---|
| Python 3.10+ | |
| [Typst](https://github.com/typst/typst) 0.13+ | `winget install --id Typst.Typst -e`，或从 release 下载 |
| 思源宋体 SC（可变字体） | 仅开发者重建字体时需要；`make_fonts.py` 会从 VF 切静态字重。发行包已内置生成好的字重 |
| [XHSecurity/Qiushi-Downloader](https://github.com/XHSecurity/Qiushi-Downloader) | 只借用它的"期号发现"，开发者自己 clone（见下）；发行包已内置锁定提交的三个文件 |

## 源码安装

```bash
git clone https://github.com/ZenXialai/qiushi-book.git
cd qiushi-book
pip install -r requirements.txt

# 期号发现依赖（源码开发时自行拉取；正式发行包已随包附带并保留 MIT 许可）
git clone https://github.com/XHSecurity/Qiushi-Downloader vendor/Qiushi-Downloader

# 从本机思源宋体 VF 切出 Regular/Bold 静态实例 → fonts/
python make_fonts.py
```

找不到上游仓库时，也可以 `set QIUSHI_REPO=D:\path\to\Qiushi-Downloader`。

> 只想要成品：请用上面的 Windows 安装版或便携版，不必执行本节。源码里 `fonts/` 不入库，开发时若要重建字重，需要自己安装或下载思源宋体 SC 可变字体。

## 用法

### 网页版（推荐）

```bash
cd web
start.bat          # Windows 双击即可；其它系统 python app.py
```

浏览器打开 <http://127.0.0.1:8720/>，选年份、期号 → 「开始生成」→ 完成后下载。

- 进度条按抓取篇数实时更新，日志可滚动查看
- 支持取消；同一期正在生成时不会重复开任务
- 「退出服务」或关掉命令行窗口即停止

### 命令行

```bash
python make.py                        # 最新一期
python make.py --issue 20             # 2026 年第 20 期（自动找目录页）
python make.py --year 2025 --issue 3
python make.py --url https://www.qstheory.cn/20261015/<id>/c.html
python make.py --issue 20 --out D:\books --force
```

分步执行：

```bash
python extract.py --issue 20 --imgdir img/2026-20 --out issue-2026-20.json
python build.py issue-2026-20.json book-2026-20.typ
typst compile book-2026-20.typ book-2026-20.pdf --font-path fonts
```

## 目录结构

```
qiushi-book/
├─ extract.py        抓取 + 结构化成 issue.json（段落/图注/小标题/图片）
├─ build.py          把 issue.json 生成 Typst 文档
├─ make.py           一条命令跑完 extract → build → typst compile
├─ make_fonts.py     从思源宋体 VF 生成静态字重
├─ paths.py          上游仓库 / 输出目录 / 字体文件的路径解析
├─ version.py        版本号唯一来源
├─ packaging/
│  ├─ build_windows.py 下载并校验固定版本运行时、组装、打包、生成 SHA256
│  ├─ launcher/       C# 启动器源码与 manifest（生成 qiushi.exe）
│  ├─ installer/      Inno Setup 安装脚本
│  ├─ runtime-requirements.txt  成品锁定的运行依赖
│  ├─ licenses/       OFL 等发行许可全文
│  ├─ assets/         应用图标
│  ├─ README-USER.txt / FONTS-README.txt / portable.flag
│  └─ README.md       打包与发布说明
├─ web/
│  ├─ app.py         本地网页服务（标准库 http.server，无第三方框架）
│  ├─ index.html     单页界面
│  ├─ list_issues.py 年份/期号列表（调上游仓库）
│  └─ start.bat      Windows 一键启动
└─ docs/             README 截图
```

运行时产生（已在 `.gitignore`）：`img/`（配图）、`issue*.json`、`book*.typ`、`output/`（成书 PDF）、`fonts/`。
成品构建产生（也已忽略）：`.build/` 缓存、`dist/` 下的运行目录与 Release 安装包/便携包/字体包。

## 已知限制

- 抓取依赖求是网现有页面结构；站点改版需要动 `extract.py` 里的正则
- 栏目名（深度调研、求是专访……）靠版式特征识别，个别期可能漏标
- 纯图片的"统计图表"只能整幅嵌入，无法还原成可编辑表格
- 需要能访问 qstheory.cn；请控制抓取频率，别给站点添麻烦

## 常见问题

**我是普通用户，需要执行 `pip install` 或安装字体、Typst 吗？**
不用。到 Releases 下载 `QiushiReader-Setup-<版本>.exe`（或解压便携版）直接运行即可。Qiushi Serif 已包含在排版成品中；单独的字体包只给需要在 Word 等其他软件里用这套字的人。

**成品弹窗说 Qiushi-Downloader 组件缺失或损坏**
启动器、运行环境与字体需要和 `qiushi.exe` 放在同一目录结构里。请不要只移动 exe；重新解压完整便携包，或重新运行安装程序。安装版日志在 `%LOCALAPPDATA%\qiushi-reader\logs`。

**下载时 Windows 提示“未知发布者”**
0.3.0 成品尚未做代码签名，请只从本项目 Releases 下载并用 `SHA256SUMS.txt` 校验；SmartScreen 可点“更多信息 → 仍要运行”。

以下为源码开发常见问题：

**`typst: command not found` / 提示找不到 typst**
`winget install --id Typst.Typst -e` 装完后新开一个终端；或把它加进 PATH。
`make.py` 会先在 PATH 里找，找不到再试 WinGet 的默认安装路径。

**提示找不到 Qiushi-Downloader**
期号发现要用它，克隆到本项目里即可：
```bash
git clone https://github.com/XHSecurity/Qiushi-Downloader vendor/Qiushi-Downloader
```
已经有的话，`set QIUSHI_REPO=D:\path\to\Qiushi-Downloader` 也行。

**正文细得看不清 / 字体像“发丝体”**
说明用的是系统里的可变字体默认实例（最细的那一档）。跑一次 `python make_fonts.py`，
它会切出 Regular/Bold 两个静态字重到 `fonts/`，排版时用 `--font-path fonts` 就不会了。

**8720 端口被占用**
`app.py` 会自动往上找空闲端口，实际地址打印在窗口里；也可以 `python app.py --port 9000`。

**Windows 控制台中文乱码**
`start.bat` 里已经 `chcp 65001`；手动运行时先 `chcp 65001` 再跑。

**抓取报错 / 抓到 0 篇**
站点改版了。`extract.py` 里靠两个正则识别文章链接与发布时间，按新页面结构改一下即可。

**中途想停**
网页上点「取消」，命令行 `Ctrl+C`；已生成的部分文件在 `img/` 里，可随时删掉重来。

## 开发与测试

```bash
python -m unittest discover -s tests -v
```

测试不联网、不需要上游仓库和字体：

- 语法检查、脚本互相引用是否有效（防"改名漏改引用"）
- `start.bat` 必须是 CRLF + ASCII（防 cmd 解析错乱）
- 不许写死开发机路径
- 命令行期号与缓存回归测试：只给 `--issue` 时中间文件仍按目标期号命名；旧版错名缓存不会被复用
- 用 `tests/fixture/` 造一份两篇文章的假数据，跑 `build.py` 并校验生成的 Typst；
  本机装了 typst 时顺便真编译一次
- 仓库里不许提交文章/图片/PDF/字体
- 打包契约：版本/依赖锁定、OFL/第三方许可随包分发、启动器环境隔离、便携与安装模式路径不串
- 若本机已有组装后的 `dist/qiushi-reader`，额外校验运行库哈希、Python 只加载受控 site-packages、字体与 Typst 真实可用

测试启动的 Python 子进程统一使用 UTF-8 输出，无需手动设置 `PYTHONUTF8`；已在 Windows + Python 3.14 上验证。

CI（`.github/workflows/ci.yml`）在 Ubuntu + Windows、Python 3.10/3.12 上跑这套测试，
另有一个 job 下载 typst 真编译一份样张。

### 自己构建发行包（Windows x64）

需要 Windows 10/11 x64、Python 3.10+、已安装 [Inno Setup 6](https://jrsoftware.org/isinfo.php)（`winget install --id JRSoftware.InnoSetup -e`）、已安装思源宋体 SC VF（或提供 `--font-regular/--font-bold`），以及位于 `vendor/Qiushi-Downloader` 的指定上游提交。

```powershell
python make_fonts.py
python packaging/build_windows.py --installer
```

首次构建会从 Python 与 Typst 官方站下载运行时并核对 SHA-256，PyPI 依赖只接受官方预编译 wheel；不会把本机的 Python、pip 缓存或安装后的第三方包直接塞进成品。输出全部写到 `dist/release/`：

| 文件 | 内容 |
|---|---|
| `QiushiReader-Setup-0.3.0.exe` | 当前用户安装版：完整运行目录 + 快捷方式 + 卸载器 |
| `QiushiReader-Portable-0.3.0.zip` | 免安装完整运行目录，解压即用 |
| `QiushiReader-Fonts-0.3.0.zip` | 可选，给其他软件用的 Qiushi Serif 两个字重、OFL 与字体安装说明 |
| `SHA256SUMS.txt` | 以上各产物的校验值 |

`--stage-only` 只组装运行目录，`--no-fonts`/`--no-installer`/`--no-portable` 可用于调试。打包结构、字体/上游许可与发布检查清单见 [packaging/README.md](packaging/README.md)。

## 免责声明

- 本项目**只提供工具**，不包含《求是》任何一期的文章、图片或成书 PDF
- 抓取内容的版权归**求是杂志社 / 求是网**所有；生成的 PDF 仅供**个人学习、研究、离线阅读**
- **不得再分发、不得商用**；请遵守目标站点的 robots.txt 与服务条款
- 本项目与求是杂志社、求是网无任何隶属或授权关系，**非官方工具**
- 使用本项目产生的任何后果由使用者自负

## 许可

本项目代码采用 [MIT](LICENSE)，版权行 `Copyright (c) 2026 ZenXialai`。

源码本身不包含上游代码或字体；**自 0.3.0 起的 Windows 发行包**随包附带 Qiushi-Downloader 的期号发现文件、Qiushi Serif 静态衍生字体和相关许可全文。第三方组件（上游 Qiushi-Downloader 的 MIT、思源宋体/OFL 1.1 与 Qiushi Serif 修改声明、Typst 的 Apache-2.0、Python 及各个 wheel）的版权与义务，详见 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) 与发行包 `licenses/`。

## 致谢

- [XHSecurity/Qiushi-Downloader](https://github.com/XHSecurity/Qiushi-Downloader)：期号与目录页发现
- [Typst](https://github.com/typst/typst)：排版引擎
- [思源宋体](https://github.com/adobe-fonts/source-han-serif)：中文字体
