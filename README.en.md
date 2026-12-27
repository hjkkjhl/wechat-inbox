# WeChat Inbox

[中文](README.md) · [Latest release](https://github.com/hjkkjhl/wechat-inbox/releases/latest) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT](LICENSE)

A Windows skill for handing selected Weixin messages and files to local Codex. Copy two spreadsheets in one selection and ask Codex to compare them, or forward an illustrated conversation through WorkBuddy. No extra inbox window is required.

## Install

Use x64 Windows, desktop Weixin, a local Codex environment with access to your files, and Python 3.13 or 3.14 on PATH. The reader uses the Python standard library.

1. Get the [skill ZIP](https://github.com/hjkkjhl/wechat-inbox/releases/latest/download/wechat-inbox-skill.zip) or the [Windows bundle](https://github.com/hjkkjhl/wechat-inbox/releases/latest/download/wechat-inbox-windows-x64.zip). Both support both input routes. The bundle adds an optional, unsigned tray app.
2. Compare `Get-FileHash .\wechat-inbox-skill.zip -Algorithm SHA256` with [SHA256SUMS](https://github.com/hjkkjhl/wechat-inbox/releases/latest/download/SHA256SUMS), substituting the chosen filename. Extract the archive before installing.
3. Run `python.exe -I -X utf8 install.py` in the extracted folder. The default destination is `%USERPROFILE%\.codex\skills\wechat-inbox`, or the skills directory under `CODEX_HOME` when configured.
4. Open a new Codex chat. Copy harmless test text in Weixin and **type** `$wechat-inbox read my WeChat clipboard and summarize it`. Copying the prompt would replace your selection.

| Use case | Weixin action | Codex request |
| --- | --- | --- |
| Text only, a single image, or several downloaded files | Select and copy once | `Read my WeChat clipboard and compare these files.` |
| Images mixed with text | Merge and forward to WorkBuddy only | Read my WeChat forward. |
| A forwarded chat card with attachments | Forward to Other apps → WorkBuddy and wait for the card to finish preparing | `Read my WeChat forward and list action items.` |

A copied chat card may contain only its title. For the full conversation use the second route. You do not have to send the draft inside WorkBuddy. Older archives require explicit selection. Your account, versions and install paths may affect availability.

## Optional features and removal

- `python.exe -I -X utf8 install.py --routing` adds a marked trigger section to the user's Codex AGENTS.md. The default install leaves that file alone.
- `python.exe -I -X utf8 install.py --status` checks the managed skill without reading anything from Weixin.
- Launch `WeChatQuiet.exe` from a stable location to minimize WorkBuddy after a matching Weixin handoff. The tray menu offers pause (暂停), resume (恢复), start at login (登录时启动) and exit (退出). A brief flash is possible. Disable login startup before removing the executable.
- `python.exe -I -X utf8 install.py --uninstall` removes the managed files and the routing section added by this installer. Modified or unmanaged installations are preserved.

## Data boundaries

The reader runs on demand. It checks the owner of the current clipboard and reads standard text, image or file data. The other route uses the WorkBuddy staging directory under your Windows profile. It never falls back between the two. The tray app monitors new ZIP events and foreground window changes. It does not open archives or poll the clipboard.

The tools do not log into Weixin, extract chat databases, send messages or make their own network requests. Extracted copies may remain in your temp folder. Material provided to Codex may be processed by your configured model or services. Share only authorized material and remove copies when done. Do not post real messages or archives in issues.

This is an independent project. It is not affiliated with Tencent, Weixin, WorkBuddy or OpenAI.
