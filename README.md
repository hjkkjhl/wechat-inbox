# WeChat Inbox · 微信收件

**在电脑微信里选好资料，回到 Codex 说一句「微信复制好了」。**

[![Windows CI](https://github.com/hjkkjhl/wechat-inbox/actions/workflows/ci.yml/badge.svg)](https://github.com/hjkkjhl/wechat-inbox/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/hjkkjhl/wechat-inbox?label=Release&color=087d67&logo=github)](https://github.com/hjkkjhl/wechat-inbox/releases/latest)
[![MIT](https://img.shields.io/badge/License-MIT-11685c)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.13%20%7C%203.14-306998)](https://www.python.org/downloads/windows/)

[English](README.en.md) · [下载安装](https://github.com/hjkkjhl/wechat-inbox/releases/latest) · [使用指南](docs/guide.md) · [隐私与数据](docs/privacy.md) · [更新记录](CHANGELOG.md)

WeChat Inbox 是一个 Windows 上的 Codex 技能。你可以把微信里刚收到的两张报价表交给 Codex 比较，也可以把一段带图的讨论交给它整理待办。日常使用无需另开收件窗口。

![纯文字、单张图片或多份文件可复制。图片加文字混合多选只能合并转发给 WorkBuddy。](docs/assets/flow.svg)

## 选哪个包

| 下载 | 适合谁 | 包内内容 |
| --- | --- | --- |
| **[轻量版](https://github.com/hjkkjhl/wechat-inbox/releases/latest/download/wechat-inbox-skill.zip)** | 大多数用户 | Codex 技能、安装脚本和指南，不含 EXE |
| [完整版](https://github.com/hjkkjhl/wechat-inbox/releases/latest/download/wechat-inbox-windows-x64.zip) | 经常合并转发，希望 WorkBuddy 自动收起 | 轻量版全部内容，另附可选的托盘工具和状态脚本 |

两个包都支持复制和合并转发。**只用复制时，无需安装 WorkBuddy。** 完整版里的托盘工具单独启动，默认不设置登录自启。[下载 SHA-256 校验值](https://github.com/hjkkjhl/wechat-inbox/releases/latest/download/SHA256SUMS)

## 第一次收件

需要 Windows x64、电脑微信、能访问本机文件的 Codex 和 [Python 3.13 或 3.14](https://www.python.org/downloads/windows/)。先在终端执行 `python.exe --version` 确认版本。

1. 下载上面的 ZIP，完整解压到一个普通文件夹。核对方法见[下载校验](docs/guide.md#下载校验)。
2. 双击 `install.cmd`，或在解压目录运行 `python.exe -I -X utf8 install.py`。默认只安装当前用户的技能，无需管理员权限。
3. 新开一个 Codex 对话。在电脑微信复制一条测试消息，再回到 Codex **手打**「微信复制好了，帮我概括」。期间别复制别的内容。

如果 Codex 没有自动识别，可以直接输入 `用 $wechat-inbox 读取我刚从微信复制的内容`。需要让各项目都明确识别两句口令，可以选择[安装全局触发规则](docs/guide.md#全局触发规则)。

## 用哪句口令

| 你要交给 Codex 的资料 | 在电脑微信中操作 | 在 Codex 中输入 |
| --- | --- | --- |
| 两个 Excel 文件 | 下载好后多选，**一次复制** | 微信复制好了，逐项对比两份报价。 |
| 多条纯文字，或单独一张图片 | 选择后复制 | 微信复制好了，提炼需求和待确认项。 |
| 图片 + 文字混合多选 | 只能合并转发到 WorkBuddy | 微信转给你了，核对图片后整理讨论。 |
| 整张聊天记录卡片，尤其是多图记录 | 转发 → 其他应用 → WorkBuddy | 微信转给你了，按顺序整理截图。 |
| 连续转发的几个包 | 每批转发一次，等待准备完成 | 微信转给你了，共三份，按时间整理。 |

**复制整张「聊天记录」卡片时，微信可能只提供标题。** 技能会提示核对，不会把一个标题当成完整对话。需要图片原件时请走转发路线。等 WorkBuddy 的转发卡片准备好就行，无需点击发送。[查看腾讯的转发说明](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Task-Bar)

## 可选的自动收起

在完整版里运行 `WeChatQuiet.exe`。当微信交接、新转发包和 WorkBuddy 主窗口在短时间内匹配时，工具会将窗口移到后面并最小化。窗口仍可能短暂出现。右键托盘图标可以暂停、恢复、切换登录启动或退出。

## 隐私与限制

- 收件脚本只在调用时运行。剪贴板和转发包各自独立，失败时不会自动切换来源。托盘工具不读剪贴板或 ZIP 正文。
- 工具没有微信登录、数据库读取、自动发消息或主动上传功能。**交给 Codex 处理的内容仍受所用模型和工作区的数据设置影响。**
- 正常取件会在本机临时目录生成副本。`--check-only` 可在不写入副本的情况下检查。请自行清理敏感资料。
- 默认匹配常见的 Windows 安装路径。微信、WorkBuddy 的版本、路径和菜单差异可能影响效果。详见[兼容性与排查](docs/guide.md#兼容性与排查)。

## 参与项目

[从源码构建](CONTRIBUTING.md) · [工作原理](docs/architecture.md) · [报告问题](https://github.com/hjkkjhl/wechat-inbox/issues/new/choose) · [安全反馈](SECURITY.md) · [MIT 许可](LICENSE)

这是独立开源项目，与腾讯、微信、WorkBuddy 和 OpenAI 均无官方隶属关系。产品名称仅用于说明兼容性。
