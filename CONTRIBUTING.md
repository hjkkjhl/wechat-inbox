# 参与 WeChat Inbox

欢迎用中文或英文提出问题、改进示例、补充兼容性测试或提交代码。请先看[行为准则](CODE_OF_CONDUCT.md)和[隐私说明](docs/privacy.md)。

## 本地验证

在 Windows x64 上使用 Python 3.13 或 3.14、PowerShell 及 .NET Framework 4.8。无需登录微信、WorkBuddy 或 Codex。

```powershell
git clone https://github.com/hjkkjhl/wechat-inbox.git
Set-Location wechat-inbox
.\tools\test.ps1
```

这个命令运行隔离安装测试、模拟剪贴板和转发包测试，编译托盘程序并生成两个发行包。编译脚本使用 Windows 自带的 .NET Framework 编译器。测试不会读取真实剪贴板或客户文件，也不启动常驻托盘程序。

| 任务 | 命令 |
| --- | --- |
| 只测试安装和卸载 | `python.exe -I -B -X utf8 tests/test_install.py` |
| 只测试剪贴板解析 | `python.exe -I -B -X utf8 tests/test_clipboard.py` |
| 只测试转发包 | `python.exe -I -B -X utf8 tests/test_archives.py` |
| 编译并测试托盘工具 | `.\tools\build.ps1 -Test` |
| 打包并对 ZIP 做安装、卸载测试 | `python.exe -I -B -X utf8 tools/package.py` |

Python 格式遵守 `ruff.toml`，C# 样式见 `.clang-format`。可选执行 `ruff check .` 和 `ruff format --check .`。

## 提交改动

1. 从更新后的 main 创建小分支，围绕一个可验证的行为提交。
2. 提交前写明复现方法、预期行为和实测的 Windows、Python 或客户端版本。新增回归用例请用代码生成模拟消息和附件。
3. 保持两种资料来源隔离。涉及剪贴板、窗口识别或文件保留的新行为，需要同步更新隐私说明与测试。
4. 提交 Pull Request，标明尚未验证的场景。不要提交实际聊天记录、访问凭据、生成的可执行文件或个人路径。

## 维护者发布流程

更新 `VERSION`、程序版本和 `CHANGELOG.md`，在目标提交上运行完整测试。确认 Windows CI 全部通过后，下载该次运行的 `wechat-inbox-distributions`，检查 ZIP 清单，核对 `SHA256SUMS`，为同一提交建立 `vX.Y.Z` 标签并创建 GitHub Release。仅使用来自受信任主分支的制品。发布后检查两个下载链接。
