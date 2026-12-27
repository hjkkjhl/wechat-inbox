# 运行方式与命令行

[使用指南](guide.md) · [隐私说明](privacy.md) · [构建与测试](../CONTRIBUTING.md)

## 组件

- `skills/wechat-inbox/SKILL.md` 负责区分「复制」和「转发」意图，要求按本次资料继续当前对话的任务。
- `skills/wechat-inbox/scripts/receive.py` 使用 Python 标准库和 Win32 API，在一次调用内完成读取。两个来源之间没有自动回退。
- `src/quiet` 是可选的 .NET Framework 托盘程序。收件脚本无需它运行。
- `install.py` 只管理当前用户的技能和选装的触发规则。安装和卸载不触发任何收件。

## 直接运行

在源码或解压目录打开 PowerShell。以下是相互独立的命令，按需要选择一条。无参数运行会实际提取最新转发。

```powershell
$reader = '.\skills\wechat-inbox\scripts\receive.py'
python.exe -I -X utf8 $reader --help
python.exe -I -X utf8 $reader --list
python.exe -I -X utf8 $reader --clipboard --check-only
python.exe -I -X utf8 $reader --clipboard
python.exe -I -X utf8 $reader --count 2 --out .\work
python.exe -I -X utf8 $reader --pick <ID> --check-only
```

将最后一行的 `<ID>` 替换为 `--list` 返回的实际编号。`--pick` 可重复传入。`--count` 表示转发包数，不能用于剪贴板。`--list --count 10` 列出最近十份元数据。

## 输出和限制

| 字段或状态 | 含义 |
| --- | --- |
| `ok` / `partial` | 数据可读，或存在跳过项、图文混合复制等不完整风险。两种情况都返回退出码 0，调用方应检查 `notice` 和 `skipped` |
| `list` | 候选包元数据，退出码 0 |
| `not_ready` / `error` | 当前请求尚未就绪或失败，退出码 1。参数错误由 argparse 返回 2 |
| `work_dir` | 本次独立输出目录。只校验时为 null |
| `receipts[].items` | 实际取得的条目，原名不控制本地文件路径 |
| `role = clipboard_text` | 剪贴板同时提供的正文，不能重复计作一个用户附件 |
| `structure` | 文字长度、段落、时间标记及占位符等统计。段落数不等同于真实消息数 |

按返回的 `path` 查看附件内容，阅读前核实用户意图。`complete` 只表示此次提供的条目处理情况，不能证明微信交付了原始会话中的每一项。

## 复制

**图片与文字混合多选只支持合并转发。** 即使剪贴板同时给出文字和文件，也无法核对微信没有交出的消息。遇到这种情况按可能缺件处理，不能将 mixed 当作成功收全的标志。

先验证剪贴板所有者为 Program Files 下的 `Tencent\Weixin\Weixin.exe` 或 `Tencent\WeChat\WeChat.exe`。在同一次打开中取得文件列表或图像以及可能伴随的 Unicode 文字。真实文件优先于预览，重复的文件名和路径会被过滤。不会解析微信私有剪贴板格式。

单次文件列表最多 300 个文件，总大小上限 512 MiB。剪贴板内存中的文本和图片分别限制为 16 MiB 和 96 MiB。本机文件需为已下载的普通文件。不支持的类型会列在 `skipped` 中。

## 转发

来源为 `%USERPROFILE%\.workbuddy\app\tmp\chat-history`。按创建时间排序，默认只取最新一份，自动选择的时间窗口为一小时。多份按接收顺序返回。ZIP 需要满足压缩文件和展开总量分别不超过 512 MiB，最多 3000 个文件。加密条目、符号链接和未列入允许列表的类型不会自动解包。嵌套压缩包作为附件保留。

## 自动收起

`Guard.cs` 将目录新增和重命名事件与前台窗口变化交给 `Rule.cs`。`Windows.cs` 核对安装路径、窗口类和主窗口属性。当前实现匹配标准安装的 Weixin 和 Program Files 下的 WorkBuddy。

离开微信或接收组件后 4.5 秒内出现 WorkBuddy 主窗口，且窗口激活未超过 2.6 秒、新包到达未超过 8.5 秒时，才尝试收起。执行前再次核对前台窗口。只处理匹配的一次事件。匹配依据为时间与窗口状态，极短时间内的手动切换仍有误判可能。可从托盘暂停。
