# WeChat Inbox · 微信收件

[首页与英文说明](https://github.com/hjkkjhl/wechat-inbox) · [完整使用指南](https://github.com/hjkkjhl/wechat-inbox/blob/main/docs/guide.md) · [隐私说明](https://github.com/hjkkjhl/wechat-inbox/blob/main/docs/privacy.md)

## 三分钟试用

1. 使用 Windows x64、电脑微信、能访问本机文件的 Codex，以及可通过 `python.exe` 启动的 Python 3.13 或 3.14。请先完整解压。
2. 双击 `install.cmd`，或在本目录运行 `python.exe -I -X utf8 install.py`。默认只在当前用户的 Codex 技能目录添加 wechat-inbox。第一次使用请新开 Codex 对话。
3. 在微信中复制一段不敏感的文字，直接手打「微信复制好了，帮我概括」。需要明确指定技能时可输入「用 $wechat-inbox 读取我刚从微信复制的资料」。
4. 多个文件先下载完成，再多选并一次复制。图片和文字混合多选只能合并转发。整张「聊天记录」卡片可能只复制到标题。此时点微信的转发菜单，选「其他应用 → WorkBuddy」，等卡片准备好，无需点发送。回到 Codex 说「微信转给你了」。

## 可选设置

- 想在不同项目中明确约定口令，可运行 `python.exe -I -X utf8 install.py --routing`，会在 Codex 用户目录的 AGENTS.md 追加一段带标记的规则。
- 只有 Windows 完整包附带 `WeChatQuiet.exe`。把它放在固定位置后双击启动，可在托盘菜单里暂停、选择登录时启动或退出。转发时 WorkBuddy 可能短暂出现。
- 退出前先在托盘取消登录时启动，再移除程序文件。卸载技能可运行 `python.exe -I -X utf8 install.py --uninstall`。如果修改过技能，请先备份。卸载不会清理已经提取的资料。
- 工具不访问微信数据库。提取的文件会留在本地临时目录，交给 Codex 后受你的模型和工作区设置影响。只处理有权分享的内容。

## Quick start

Extract the entire archive. On x64 Windows with Python 3.13 or 3.14, Weixin and local Codex, run `python.exe -I -X utf8 install.py`. Open a new Codex chat. Copy an item in Weixin and type `$wechat-inbox read my WeChat clipboard`. For mixed image and text selections, use merged forwarding only. For bundled history, forward to WorkBuddy, wait for its card and type `$wechat-inbox read my WeChat forward`. Sending the draft in WorkBuddy is unnecessary. A copied card may contain only its title.

The optional Windows bundle includes a tray app. It starts only when you launch it. Disable startup from the tray before quitting and removing it. Use `python.exe -I -X utf8 install.py --uninstall` to remove the managed skill. Review and remove temporary copies separately.
