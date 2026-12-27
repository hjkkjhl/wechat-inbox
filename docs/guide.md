# 使用指南

[首页](../README.md) · [数据处理](privacy.md) · [技术说明](architecture.md)

## 下载校验

从[同一版本的发布页](https://github.com/hjkkjhl/wechat-inbox/releases)下载 ZIP 和 `SHA256SUMS`。在下载目录打开 PowerShell，按实际文件名运行下列命令。

```powershell
Get-FileHash -Algorithm SHA256 .\wechat-inbox-skill.zip
Get-Content .\SHA256SUMS
```

核对同名文件的哈希，字母大小写不影响结果。若不一致，停止使用本次下载。哈希可用于核对文件内容。托盘程序没有代码签名，想自行编译可以参考[构建指南](../CONTRIBUTING.md)。不需要管理员权限、添加证书或修改系统安全设置。

## 安装与更新

完整解压 ZIP 后在目录中运行 `python.exe -I -X utf8 install.py`，或双击 `install.cmd`。脚本默认只安装以下技能目录，运行时无需第三方 Python 包。

```text
%USERPROFILE%\.codex\skills\wechat-inbox\
  SKILL.md
  agents\openai.yaml
  scripts\receive.py
  .wechat-inbox-install.json
```

设有 `CODEX_HOME` 时，脚本使用其下的 `skills` 目录。支持绝对本地路径。可运行 `python.exe -I -X utf8 install.py --status` 检查安装状态。Codex 打开的终端也需要能找到 `python.exe`。

更新时解压新版到新目录，再运行同一安装命令。安装器会比对上次记录的文件清单和哈希。存在同名手动安装、额外文件、个人修改或链接目录时，先备份并手动移开冲突目录，再重试。不要把收件资料放到技能目录。

## 全局触发规则

默认允许 Codex 自动挑选这个技能。新对话中可用 `$wechat-inbox` 明确调用。若希望在不同项目中都约定相同的口令，可选装额外的全局规则。

```powershell
python.exe -I -X utf8 install.py --routing
```

这会在 Codex 用户目录的 `AGENTS.md` 追加一段以 `<!-- wechat-inbox:start -->` 和 `<!-- wechat-inbox:end -->` 标记的规则。原有文件需为 UTF-8。安装前可在 `install.py` 中查看规则全文。手动修改该段后，安装器会要求先处理冲突。

## 选择资料

### 微信复制好了

在电脑微信里下载文件，选好一项或多项后只复制一次。回到 Codex 直接输入任务。连续分几次复制通常只保留最后一次。截图、复制口令本身或使用会接管剪贴板的工具，都可能覆盖刚才的内容。

- 多份文件一起复制时，核对实际收到的数量和文件类型。
- 复制适用于纯文字、单张图片或多份已下载文件。图片和文字混在同一次多选里时，直接合并转发。
- 如果复制整张合并记录只得到标题，请走转发路线。技能不会擅自改读旧转发。

### 微信转给你了

1. 安装并按需登录 Windows 版 WorkBuddy。在电脑微信里选中消息点「合并转发」，或直接转发一张已有的聊天记录卡片。
2. 在「其他应用」中选择 WorkBuddy。有些版本需要先点「选择电脑中的应用」。
3. 等转发卡片准备完成，无需发送草稿。若启用了自动收起，等文件准备几秒即可。
4. 回到 Codex 输入「微信转给你了，先核对图片数量」。连续转了几批时注明批次数，或说明具体时间。

默认读取最新一份。一批含多张图片仍算一份。最新包仍在写入时会短暂等待。若候选超过一小时、时间冲突或批次数不足，脚本返回提示，不自动改读更早资料。WorkBuddy 可能清理早期缓存，应及时处理。[腾讯关于添加微信聊天记录的说明](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Task-Bar)

## 可选托盘工具

在 Windows 完整版中，把 `WeChatQuiet.exe` 放到固定位置再启动。右键通知区域中的图标可暂停、恢复、切换「登录时启动」或退出。程序不常驻读取聊天。它结合新转发 ZIP 文件事件和前台窗口变化来决定是否收起 WorkBuddy。

- 看到窗口短暂闪现属于可能的正常现象。匹配不确定时工具会跳过。
- 登录启动通过当前用户的启动文件夹快捷方式实现。移动、替换 EXE 前先取消该选项并退出旧程序。
- 从完整包目录运行 `.\tray-status.ps1` 查看运行状态和本次运行的计数。源码对应 `tools/tray-status.ps1`。计数在退出后清空。

## 兼容性与排查

实际桌面验证环境为 Windows 11 x64、微信 4.2.2.7、WorkBuddy 5.13.2、Python 3.13。其他组合可能不同。自动化测试使用模拟资料，不代表每个客户端版本都已实测。

| 现象 | 建议 |
| --- | --- |
| Codex 找不到技能 | 检查 `--status`，确认终端和 Codex 的 `CODEX_HOME` 一致，再新开对话 |
| 剪贴板来源无法确认 | 在电脑微信重新复制，用手打口令。检查是否为默认安装位置或被剪贴板管理器接管 |
| 只得到一行聊天记录标题 | 在微信里将该卡片转发给 WorkBuddy |
| 图片和文字混合多选 | 只能合并转发到 WorkBuddy，重复复制也无法确认收全 |
| 多份文档的数量不同 | 等每个文件下载完成，重新一次性复制。仍缺附件时改用合并转发 |
| 其他应用菜单没有 WorkBuddy | 检查客户端版本和本机安装。这个项目不会向微信菜单注入新入口 |
| 没有新转发 | 先确认卡片准备成功、时间匹配。不要用上次的缓存代替当前资料 |
| 托盘没有收起窗口 | 检查暂停状态、收件目录及安装位置。窗口已切走、包到得太晚或非主窗口时会跳过 |
| 不支持的路径 | 默认只认 Program Files 下的标准微信程序和 WorkBuddy 目录。网络盘、链接和云端占位文件可能被拒绝 |

## 卸载

1. 如使用托盘程序，先取消「登录时启动」，退出后删除自己解压的工具文件。
2. 在解压目录运行 `python.exe -I -X utf8 install.py --uninstall`。这会移除安装器管理的技能文件和由它追加的触发规则。不会删除整个 Codex 配置目录。
3. 按需清理自己生成的本地副本。WorkBuddy 缓存、微信原文件与已有 Codex 对话均单独管理。
