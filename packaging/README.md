# 打包与发布（Windows x64）

这里只服务发布者和贡献者。**普通用户只需要从 GitHub Releases 下载成品，不需要看这一页。**

## 给用户什么

| Release 资产 | 用途 |
|---|---|
| `QiushiReader-Setup-<版本>.exe` | 主推。当前用户安装到 `%LOCALAPPDATA%\Programs\QiushiReader`，无需管理员权限；创建开始菜单和桌面快捷方式，可在「设置 → 应用」卸载。 |
| `QiushiReader-Portable-<版本>.zip` | 完整解压后运行 `QiushiReader\qiushi.exe`。程序、字体、输出、日志都在同一目录；适合移动硬盘/U 盘。 |
| `QiushiReader-Fonts-<版本>.zip` | 可选。只给需要在本机 Word 等其他软件里用 Qiushi Serif 的人；成品的 Typst 已直接读取包内字体。包含 OFL 全文与安装说明。 |
| `SHA256SUMS.txt` | 三个二进制/归档资产的 SHA-256。 |

GitHub 自动生成的 “Source code” 包是源码，**不会**包含字体、运行库或版权文章。不要把它当作成品。

## 成品里到底有什么

- `qiushi.exe`：C# WinForms 启动器，无黑框；设置隔离环境变量后用包内 `runtime\pythonw.exe -X utf8 -m web.app` 启动本地服务，并打开浏览器。
- `runtime\`：python.org 官方 Windows embeddable Python 3.14.3（x64）；白名单式 `python314._pth` **不自动加载用户 site-packages**。Typst 0.15.1；以及由 `runtime-requirements.txt` 精确锁定、仅接受预编译 wheel 的 requests / BeautifulSoup / lxml / Pillow / python-docx 等运行依赖。Word 版由纯 Python 的 `build_docx.py` 生成，不依赖本机安装 Office 或 Typst。
- `fonts\`：`QiushiSerif-Regular.ttf` 与 `QiushiSerif-Bold.ttf`。由思源宋体 SC VF 2.003 实例化并改名为 Qiushi Serif，SIL OFL 1.1 允许随软件再分发；没有使用保留名 `Source`。**不分发、不内置 fonttools / brotli**，它们只在开发者运行 `make_fonts.py` 时用。
- `vendor\Qiushi-Downloader\`：仅 `scraper.py`、`models.py` 与许可证，固定在上游提交 `3a2afd38cd2d11c01a7cbe662474f324217ca5f3`；只用于期号/目录发现。源码仓库不提交这三个文件，源码开发者自行 clone。
- `licenses\`：本项目 MIT、第三方声明、OFL 1.1 全文、上游 MIT、Typst Apache-2.0 LICENSE/NOTICE、Python PSF LICENSE。
- `使用说明.txt`：给最终用户的操作步骤和常见问题。
- 不包含任何求是文章、图片或成书 PDF / Word。

### 安装版与便携版数据落点

| | 程序与字体 | 可变数据/缓存/日志 | 成书 PDF / Word |
|---|---|---|---|
| 安装版 | `%LOCALAPPDATA%\Programs\QiushiReader` | `%LOCALAPPDATA%\qiushi-reader` | `文档\求是出品`（可由启动器环境变量覆盖） |
| 便携版（有 `portable.flag`） | 解压目录 | `data\` | `output\` |
| 源码开发 | 仓库目录 | 仓库目录（中间文件） | `output\`，仍支持 `--out` / `QIUSHI_OUT` |

路径统一由 `paths.py` 解析。打包模式下不会回退到构建机源码路径；缺组件会在网页环境栏和启动器日志中指出。

## 构建前提

- Windows 10/11 x64；Python 3.10+（发布者机器使用 3.14.3；构建脚本调用本机 Python 驱动 pip，仅下载 cp314 win_amd64 wheel，不复制本机已安装包）。
- [Inno Setup 6](https://jrsoftware.org/isinfo.php)：`winget install --id JRSoftware.InnoSetup -e`；`ISCC.exe` 在 PATH 或 `%LOCALAPPDATA%\Programs\Inno Setup 6` 下即可，也可设 `QIUSHI_ISCC`。
- .NET Framework 4.x 的 `csc.exe`（Windows 自带），可用 `QIUSHI_CSC` 指定。
- `vendor\Qiushi-Downloader` 位于锁定提交；缺失时构建脚本会 clone 到 `.build\cache` 并 checkout 固定提交。`QIUSHI_UPSTREAM` 可指定其他检出，但提交不符会拒绝。
- `fonts\QiushiSerif-{Regular,Bold}.ttf`：开发者运行 `python make_fonts.py` 得到；构建逐一核对 SHA-256，不接受被替换或损坏的字体。
- 首次下载 Python/Typst 官方包到 `.build\cache` 并核对固定 SHA-256；PyPI 只用 `--only-binary=:all:` 的官方 wheel。

## 构建

```powershell
python make_fonts.py                 # 仅当 fonts/ 尚未生成
python packaging/build_windows.py    # 全量：运行目录 + 便携包 + 字体包 + 安装器 + 校验值
python packaging/build_windows.py --stage-only   # 只组装 dist/qiushi-reader
```

可选开关：`--no-portable`、`--no-fonts`、`--no-installer`。脚本只清理 `dist\` 下白名单范围，不会改你的源码缓存或用户文档。一次全量构建约一分钟（取决于磁盘）。

输出在 `dist\release\`：Setup exe、Portable zip、Fonts zip、`SHA256SUMS.txt`。版本号唯一来源是仓库根的 `version.py`，同时核对启动器 AssemblyVersion、发行说明与打包契约测试。0.4.0 实测体积（压缩后）：Setup 约 57.3 MiB（60,107,153 bytes）、Portable 约 80.6 MiB（84,504,381 bytes）、Fonts 约 34.5 MiB（36,154,671 bytes），运行目录展开约 166.8 MiB。体积主要来自两套完整的中文静态字重，ZIP 内再压缩字体收益有限；0.4.0 相对 0.3.0 新增 python-docx、lxml 及 Word 构建/图片自愈模块。

## 发布前检查

```powershell
# 单元/契约/构建产物检查；本机有 dist\qiushi-reader 时会检查实际组装目录
python -X utf8 -m unittest discover -s tests -v

# 校验发布文件
Get-Content dist\release\SHA256SUMS.txt
Get-FileHash dist\release\*.zip, dist\release\*.exe -Algorithm SHA256
```

还应在**干净目录/干净 Windows 用户**上人工验收至少一次：

1. 把 Portable ZIP 解压到路径含空格的目录，确认是 `QiushiReader\qiushi.exe`；双击后浏览器自动打开，网页页脚显示版本/运行模式，环境栏无缺失。
2. 在网页生成最新一期，分别选默认「PDF + Word」、仅 Word、仅 PDF，确认对应成品落在 `output\`；用 Word/WPS 打开 `.docx` 确认真实段落/标题/图片可编辑，自动化测试中的 `WordDocumentTest` 会独立重开文件检查结构。退出后确认没有残留后台 Python 进程。便携版缓存/日志在资料夹内 `data\`，不写程序目录。
3. 运行 Setup（当前用户、无需管理员），从开始菜单启动，确认 PDF 与 Word 到 `文档\求是出品`；可卸载且不破坏其他文件。自动化环境用 `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=<临时目录>` 做隔离烟测，正式人工验收后再留桌面快捷方式。
4. 再双击一次：应只恢复/打开已有页面，不启动第二个服务。
5. 字体包只含两个 TTF、`OFL.txt`、`安装说明.txt`，不带任何文章或 PDF。

当前没有 Authenticode 代码签名证书，因此 SmartScreen 可能提示未知发布者；README 与用户说明已如实告知，不把 “无病毒提示” 当作已验证事实。若以后购买证书，再在发布流程追加签名和验签，不能用自签证书冒充受信任发布者。

## GitHub 发布顺序

1. 更新 `CHANGELOG.md`、README 与版本号；运行测试与成品烟测，检查 `git status` 无输出、无文章/图片/PDF/字体/大二进制误入 Git（`dist/`、`.build/`、`fonts/` 均忽略）。
2. 提交并推送主分支（`git push origin main`），确认 CI 通过。安装包和字体是 **Release 附件**，不提交进 Git 历史。
3. 给该提交打并推送标签（如 `git tag -a v0.4.0 -m "v0.4.0"` → `git push origin v0.4.0`）。
4. 创建 GitHub Release（`gh release create v0.4.0 dist/release/QiushiReader-Setup-0.4.0.exe dist/release/QiushiReader-Portable-0.4.0.zip dist/release/QiushiReader-Fonts-0.4.0.zip dist/release/SHA256SUMS.txt --title "v0.4.0" --notes-file <notes>`）。说明里写清 PDF + 可编辑 Word、安装/便携区别、无需管理员或 Office、首次使用联网、未签名提示、Qiushi Serif/OFL 修改与第三方随包声明。
5. 用 `gh release view v0.4.0 --json assets,isDraft,isPrerelease,url` 核对资产齐全且非草稿/非预发布；从公开资产 URL 下载一遍校验 SHA-256，优先安装版真实全新环境验收。发布后不要静默替换同名资产；有问题就发补丁版本。

## 第三方合规提醒

- **字体**：继续使用不得用保留字体名发布修改版。修改后的字体叫 Qiushi Serif；完整 OFL 1.1、版权和修改说明随成品与字体包分发。OFL 允许收费/随软件提供，但不得单独出售字体，也不得阻止接收者再分发；不要声称字体的版权归本项目。
- **Qiushi-Downloader (MIT)**：复制许可证和版权声明，只分发必要文件；若修改了上游代码需在副本中显著说明。
- **Typst (Apache-2.0)**、**Python (PSF)** 与各 Python wheel：保留对应许可/声明；升级任一组件时更新 `THIRD-PARTY-NOTICES.md`、version pins 与测试。
- 本项目仍不随包分发抓取到的杂志文章/图片/PDF；用户生成的 PDF 仅供个人使用。若以后改变字体或上游来源，先重查许可和保留名，不把本地“电脑里能用”当成“可以随便再分发”。
