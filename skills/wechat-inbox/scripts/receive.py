"""Read a requested WorkBuddy forward or one explicitly copied Weixin item. No polling service."""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath

INBOX = Path.home() / ".workbuddy" / "app" / "tmp" / "chat-history"
TEXT = {".txt", ".md"}
ATTACHMENTS = TEXT | set(
    (
        ".doc .docx .xls .xlsx .csv .tsv .ppt .pptx .pdf .rtf .wps .et .dps .odt .ods .odp "
        ".jpg .jpeg .png .bmp .gif .webp .heic .heif .tif .tiff .avif "
        ".mp3 .m4a .aac .silk .wav .amr .ogg .mp4 .mov .avi .webm .mkv "
        ".json .html .xml .eml .zip .rar .7z"
    ).split()
)
LIMIT = 512 * 1024 * 1024


class Unavailable(Exception):
    pass


def catalogue(folder):
    if not folder.is_dir() or (
        folder.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise Unavailable(
            "本机未找到 WorkBuddy 微信收件目录。请检查是否已转发到 WorkBuddy 并出现卡片。"
        )
    records = []
    for file in folder.glob("*.zip"):
        try:
            info = file.lstat()
        except FileNotFoundError:
            continue
        if (
            not stat.S_ISREG(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            continue
        stamp = getattr(info, "st_birthtime", info.st_mtime)
        moment = dt.datetime.fromtimestamp(stamp).astimezone()
        identifier = (
            moment.strftime("%Y%m%d-%H%M%S-") + hashlib.sha256(file.name.encode()).hexdigest()[:8]
        )
        records.append(
            (
                stamp,
                file,
                {
                    "id": identifier,
                    "time": moment.isoformat(timespec="seconds"),
                    "bytes": info.st_size,
                },
            )
        )
    return sorted(records, key=lambda r: (r[0], r[2]["id"]), reverse=True)


def listing(rows):
    return [r[2] for r in rows]


def select(rows, args):
    if args.pick:
        wanted = set(args.pick)
        batch = [r for r in rows if r[2]["id"] in wanted]
        if len(batch) != len(wanted):
            raise Unavailable("指定的转发包已不可用，未改读其他资料。")
    else:
        count = args.count or 1
        batch = rows[:count]
        if len(batch) < count:
            raise Unavailable(f"只找到 {len(batch)} 份转发包，请等 WorkBuddy 卡片准备好后重试。")
        if time.time() - batch[-1][0] > 3600:
            raise Unavailable(
                "候选包中有超过一小时的记录。先核对接收时间，再用 --pick 选择所需编号。"
            )
        if len(rows) > count and abs(rows[count][0] - batch[-1][0]) < 0.001:
            raise Unavailable("有同时到达的转发包。请按编号选择，或按实际转发数量指定 --count。")
    return batch[::-1]


def name_of(item):
    name = item.filename
    if not item.flag_bits & 0x800:
        try:
            raw = name.encode("cp437")
            for codec in ("utf-8", "gb18030"):
                try:
                    name = raw.decode(codec)
                    break
                except UnicodeError:
                    continue
        except UnicodeError:
            pass
    return PurePosixPath(name.replace("\\", "/")).name[:400]


def decode_text(data):
    encodings = ("utf-16",) if data[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "gb18030")
    for encoding in encodings:
        try:
            return data.decode(encoding), encoding
        except UnicodeError:
            continue
    return None, None


def describe_file(shown, path):
    shown["path"] = str(path)
    if shown["type"] in TEXT and shown["bytes"] <= 8 * 1024 * 1024:
        body, encoding = decode_text(path.read_bytes())
        shown["encoding"] = encoding
        if body is not None:
            shown["preview"] = body[:2400] if shown["number"] <= 4 else body[:250]
            shown["truncated"] = len(body) > len(shown["preview"])


# One-shot clipboard path. Open only for --clipboard. Never read history, register listeners,
# change the clipboard, or consult WorkBuddy when a copied item cannot be verified.
def copied_by_weixin(user, kernel):
    import ctypes as c
    from ctypes import wintypes as w

    hwnd = api(user, "GetClipboardOwner", w.HWND)()
    pid = w.DWORD()
    if not hwnd or not api(user, "GetWindowThreadProcessId", w.DWORD, w.HWND, c.POINTER(w.DWORD))(
        hwnd, c.byref(pid)
    ):
        return False
    proc = api(kernel, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)(0x1000, False, pid)
    if not proc:
        return False
    try:
        name = c.create_unicode_buffer(1024)
        size = w.DWORD(len(name))
        query = api(
            kernel,
            "QueryFullProcessImageNameW",
            w.BOOL,
            w.HANDLE,
            w.DWORD,
            w.LPWSTR,
            c.POINTER(w.DWORD),
        )
        if not query(proc, 0, name, c.byref(size)):
            return False
        base = Path(os.environ.get("ProgramW6432", r"C:\Program Files")) / "Tencent"
        return Path(name.value) in (base / "Weixin" / "Weixin.exe", base / "WeChat" / "WeChat.exe")
    finally:
        api(kernel, "CloseHandle", w.BOOL, w.HANDLE)(proc)


def api(library, name, returns, *args):
    fn = getattr(library, name)
    fn.restype, fn.argtypes = returns, args
    return fn


def read_drop(handle):
    import ctypes as c
    from ctypes import wintypes as w

    query = api(c.windll.shell32, "DragQueryFileW", w.UINT, w.HANDLE, w.UINT, w.LPWSTR, w.UINT)
    count = query(handle, 0xFFFFFFFF, None, 0)
    if not 1 <= count <= 300:
        raise Unavailable("没有可直接读取的文件或一次复制的文件超过 300 个。")
    paths = []
    for index in range(count):
        n = query(handle, index, None, 0)
        if not 0 < n < 32768:
            raise Unavailable("微信没有提供完整文件路径，请先下载再复制。")
        buf = c.create_unicode_buffer(n + 1)
        if query(handle, index, buf, n + 1) != n:
            raise Unavailable("微信没有提供完整文件路径，请先下载再复制。")
        paths.append(Path(buf.value))
    return paths


def copied_bytes(kernel, handle, maximum):
    import ctypes as c
    from ctypes import wintypes as w

    n = api(kernel, "GlobalSize", c.c_size_t, w.HANDLE)(handle)
    if not 0 < n <= maximum:
        raise Unavailable("复制的内容为空或过大，请复制本地文件。")
    addr = api(kernel, "GlobalLock", c.c_void_p, w.HANDLE)(handle)
    if not addr:
        raise Unavailable("微信尚未提供可读内容，请重新复制。")
    try:
        return c.string_at(addr, n)
    finally:
        api(kernel, "GlobalUnlock", w.BOOL, w.HANDLE)(handle)


def unicode_body(raw):
    # CF_UNICODETEXT ends at the first UTF-16 NUL, before any allocation padding.
    return raw[: len(raw) // 2 * 2].decode("utf-16-le", errors="replace").partition("\0")[0]


def with_chat_text(kind, media, available, get, kernel):
    """Get accompanying text before closing this same clipboard snapshot."""
    if not available(13):
        return kind, media
    try:
        handle = get(13)
        if not handle:
            raise Unavailable("微信同时提供了文字格式，但未能取得文字。")
        body = unicode_body(copied_bytes(kernel, handle, 16 * 1024**2))
    except (Unavailable, OSError):
        return "mixed", (kind, media, None)
    # Some file drops offer an alternative display label or local path only.
    labels = {"[图片]", "[文件]", "[视频]", "[语音]", "[image]", "[file]"}
    if kind == "files":
        for path in media:
            labels.update((path.name.casefold(), str(path).casefold()))
            if path.is_absolute():
                labels.add(path.as_uri().casefold())
    lines = [line.strip().strip('"').casefold() for line in body.splitlines() if line.strip()]
    if not lines or all(line in labels for line in lines):
        return kind, media
    return "mixed", (kind, media, body)


def text_structure(body):
    stripped = body.strip()
    marker = stripped in ("[聊天记录]", "【聊天记录】", "聊天记录", "[Chat History]")
    return {
        "characters": len(stripped),
        "paragraphs": len(re.split(r"\r?\n\s*\r?\n", stripped)) if stripped else 0,
        "time_marks": len(
            re.findall(r"(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?(?!\d)", stripped)
        ),
        "attachment_markers": len(
            re.findall(r"[\[【](?:图片|文件|视频|语音|小程序|动画表情|表情|链接)[\]】]", stripped)
        ),
        "card_marker_only": marker,
        "possible_card_title": marker
        or (
            len(stripped) <= 120
            and len(stripped.splitlines()) == 1
            and "聊天记录" in stripped
            and not re.search(r"\d{1,2}[:：]\d{2}", stripped)
        ),
    }


def clip_payload():
    if sys.platform != "win32":
        raise Unavailable("请在这台 Windows 电脑上使用微信复制收件。")
    import ctypes as c
    from ctypes import wintypes as w

    u, k = c.windll.user32, c.windll.kernel32
    opening = api(u, "OpenClipboard", w.BOOL, w.HWND)
    for _ in range(8):
        if opening(None):
            break
        time.sleep(0.06)
    else:
        raise Unavailable("剪贴板正在被占用，请稍后重试。")
    try:
        if not copied_by_weixin(u, k):
            raise Unavailable(
                "当前剪贴板来源无法确认为电脑微信，未读取内容。请在微信里重新复制，然后手打“微信复制好了”。"
            )
        available = api(u, "IsClipboardFormatAvailable", w.BOOL, w.UINT)
        get = api(u, "GetClipboardData", w.HANDLE, w.UINT)
        # Prefer real files to thumbnail formats. The transcript can accompany either.
        if available(15):  # CF_HDROP
            drop = get(15)
            if not drop:
                raise Unavailable("微信没有提供文件，请先下载完成再复制。")
            return with_chat_text("files", read_drop(drop), available, get, k)
        png = api(u, "RegisterClipboardFormatW", w.UINT, w.LPCWSTR)("PNG")
        for fmt, kind in [(png, "png"), (8, "dib"), (13, "text")]:
            if fmt and available(fmt):
                handle = get(fmt)
                if handle:
                    raw = copied_bytes(k, handle, (16 if kind == "text" else 96) * 1024**2)
                    if kind == "text":
                        return kind, raw
                    return with_chat_text(kind, raw, available, get, k)
        raise Unavailable(
            "这次微信复制没有提供标准文件、图片或文字。需要完整聊天和附件时可用合并转发。"
        )
    finally:
        api(u, "CloseClipboard", w.BOOL)()


def clip_data(kind, raw):
    import struct

    if kind == "text":
        body = unicode_body(raw)
        if not body.strip():
            raise Unavailable("微信复制的文字为空。")
        return "微信复制.txt", body.encode("utf-8")
    if kind == "png" and raw.startswith(b"\x89PNG\r\n\x1a\n"):
        pos = raw.find(b"\x00\x00\x00\x00IEND\xaeB\x60\x82")
        if pos >= 8:
            return "微信图片.png", raw[: pos + 12]
    if kind == "dib" and len(raw) >= 40:
        header, width, height, planes, bits, compression = struct.unpack_from("<IiiHHI", raw)
        colors = struct.unpack_from("<I", raw, 32)[0]
        if (
            header in (40, 52, 56, 108, 124)
            and width > 0
            and height
            and planes == 1
            and bits in (1, 4, 8, 16, 24, 32)
            and compression in (0, 3)
        ):
            masks = 12 if header == 40 and compression == 3 else 0
            palette = colors or ((1 << bits) if bits <= 8 else 0)
            offset = header + masks + palette * 4
            end = offset + ((width * bits + 31) // 32) * 4 * abs(height)
            if end <= len(raw):
                return "微信图片.bmp", struct.pack(
                    "<2sIHHI", b"BM", end + 14, 0, 0, offset + 14
                ) + raw[:end]
    raise Unavailable("这张微信图片的格式未能识别，请另存后直接提供原文件。")


def local_stat(path):
    import ctypes as c
    from ctypes import wintypes as w

    if (
        len(path.drive) != 2
        or not path.is_absolute()
        or ":" in str(path)[2:]
        or ".." in path.parts
        or os.path.isreserved(path)
        or api(c.windll.kernel32, "GetDriveTypeW", w.UINT, w.LPCWSTR)(path.anchor) != 3
    ):
        raise Unavailable("仅接收已下载到本机的普通文件。")
    for parent in reversed(path.parents):
        if parent.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise Unavailable("复制的文件位于链接目录，请改为本机普通文件。")
    info = path.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise Unavailable("复制的项目不是本机普通文件，请先下载原件再复制。")
    if not info.st_size:
        raise Unavailable("微信文件为空，请先等下载完成再复制。")
    return info


def read_clipboard(dest):
    import io

    kind, payload = clip_payload()
    primary = kind
    body = None
    if kind == "mixed":
        primary, payload, body = payload
    if primary == "files":
        sources = [(p.name, p, None) for p in payload]
    else:
        name, blob = clip_data(primary, payload)
        sources = [(name, None, blob)]
    if body is not None:
        sources.append(("微信复制.txt", None, body.encode("utf-8")))
    result = {
        "source": "wechat_clipboard",
        "kind": kind,
        "read_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "items": [],
        "skipped": [],
    }
    if kind == "mixed" and body is None:
        result["skipped"].append(
            {"type": ".txt", "reason": "微信附带的文字无法读取，已保留可读附件。"}
        )
    total = 0
    for index, (name, path, data) in enumerate(sources, 1):
        ext = Path(name).suffix.lower()
        shown = {"number": index, "type": ext if ext in ATTACHMENTS else "other"}
        if path is None and ext == ".txt":
            shown["role"] = "clipboard_text"
            shown["structure"] = text_structure(data.decode("utf-8"))
            if kind == "text" and shown["structure"]["possible_card_title"]:
                result["notice"] = (
                    "仅见一行含聊天记录标记的文字。如果复制的是合并卡片，只取得标题或提示，未取得内部消息或附件。"
                )
        if dest:
            shown["source_name"] = name
        if ext not in ATTACHMENTS:
            result["skipped"].append(dict(shown, reason="不支持的文件类型"))
            continue
        if path:
            before = local_stat(path)
            size = before.st_size
        else:
            size = len(data)
        total += size
        if total > LIMIT:
            raise Unavailable("复制内容超过本工具 512 MiB 上限，请分批复制。")
        shown["bytes"] = size
        with path.open("rb") if path else io.BytesIO(data) as source:
            if path and not os.path.samestat(before, os.fstat(source.fileno())):
                raise Unavailable("复制的文件发生变动，请在下载完成后重新复制。")
            if dest:
                target = dest / f"{index:04d}{ext}"
                with target.open("xb") as output:
                    shutil.copyfileobj(source, output, 256 * 1024)
                describe_file(shown, target)
            else:
                while source.read(256 * 1024):
                    pass
            if source.tell() != size or (
                path and os.fstat(source.fileno()).st_mtime_ns != before.st_mtime_ns
            ):
                raise Unavailable("文件仍在更新，请下载完成后重新复制。")
        result["items"].append(shown)
    # Weixin may silently drop part of a multi-selection before placing it on the clipboard.
    mixed_images = kind == "mixed" and any(
        item["type"]
        in {
            ".png",
            ".bmp",
            ".jpg",
            ".jpeg",
            ".webp",
            ".gif",
            ".avif",
            ".heic",
            ".heif",
            ".tif",
            ".tiff",
        }
        for item in result["items"]
    )
    if mixed_images:
        result["notice"] = (
            "图片和文字混合多选只能合并转发。剪贴板可能缺图或缺文字，不能确认收全。"
            "请在电脑微信选「合并转发 → 其他应用 → WorkBuddy」，完成后说“微信转给你了”。"
        )
    result["complete"] = not result["skipped"] and not mixed_images
    return result


def read_one(row, dest, check_only):
    _, file, meta = row
    before = file.lstat()
    if (
        not stat.S_ISREG(before.st_mode)
        or getattr(before, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise Unavailable("收件文件已被替换，请重新查看收件列表。")
    if before.st_size == 0 or before.st_size != meta["bytes"]:
        raise Unavailable("转发包尚未写完。")
    if before.st_size > LIMIT:
        raise Unavailable("转发包超过本工具的 512 MiB 自动处理上限，请仅提取所需文件。")
    result = dict(meta, items=[], skipped=[])
    with zipfile.ZipFile(file) as archive:
        entries = [i for i in archive.infolist() if not i.is_dir()]
        if not entries:
            raise Unavailable("转发包中没有文件。")
        if len(entries) > 3000 or sum(i.file_size for i in entries) > LIMIT:
            raise Unavailable("解包内容超过 3000 项或 512 MiB，已停止自动解包。")
        for index, item in enumerate(entries, 1):
            name = name_of(item)
            ext = Path(name).suffix.lower()
            shown = {
                "number": index,
                "type": ext if ext in ATTACHMENTS else "other",
                "bytes": item.file_size,
            }
            if not check_only:
                shown["source_name"] = name
            reason = None
            if item.flag_bits & 1:
                reason = "加密附件"
            elif stat.S_ISLNK(item.external_attr >> 16):
                reason = "链接"
            elif not check_only and ext not in ATTACHMENTS:
                reason = "未自动解包的文件类型"
            if reason:
                result["skipped"].append(dict(shown, reason=reason))
                continue
            # Use generated leaf names exclusively. ZIP paths never control the filesystem.
            try:
                with archive.open(item) as source:
                    if check_only:
                        while source.read(256 * 1024):
                            pass
                    else:
                        path = dest / f"{index:04d}{ext}"
                        with path.open("xb") as output:
                            shutil.copyfileobj(source, output, 256 * 1024)
                        if path.stat().st_size != item.file_size:
                            raise zipfile.BadZipFile()
                        describe_file(shown, path)
                result["items"].append(shown)
            except (RuntimeError, zipfile.BadZipFile, NotImplementedError, EOFError) as err:
                if not check_only:
                    (dest / f"{index:04d}{ext}").unlink(missing_ok=True)
                result["skipped"].append(dict(shown, reason=type(err).__name__))
    after = file.lstat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise Unavailable("转发包仍在更新。")
    result["complete"] = not result["skipped"]
    return result


def receive(args, folder=INBOX, wait=5):
    deadline = time.monotonic() + wait
    rows = []
    batch = []
    while not args.clipboard:
        try:
            rows = catalogue(folder)
            if args.list:
                return {"status": "list", "candidates": listing(rows[: args.count or 5])}
            batch = select(rows, args)
            if not all(r[2]["bytes"] and zipfile.is_zipfile(r[1]) for r in batch):
                raise Unavailable("转发包仍在准备或格式不完整，请等待卡片准备完成后再试。")
            break
        except Unavailable as err:
            if args.list or args.pick or time.monotonic() >= deadline:
                return {
                    "status": "not_ready",
                    "reason": str(err),
                    "candidates": listing(rows[: args.count or 3]),
                }
            time.sleep(0.5)
    root = None
    try:
        if not args.check_only:
            if args.out:
                args.out.mkdir(parents=True, exist_ok=True)
            root = Path(tempfile.mkdtemp(prefix="wechat-inbox-", dir=args.out)).resolve()
        receipts = []
        if args.clipboard:
            receipts.append(read_clipboard(root))
        for row in batch:
            dest = None
            if root:
                dest = root / row[2]["id"]
                dest.mkdir()
            receipts.append(read_one(row, dest, args.check_only))
        status = "ok" if all(x["complete"] for x in receipts) else "partial"
        return {"status": status, "work_dir": str(root) if root else None, "receipts": receipts}
    except Exception:
        if root is not None:
            shutil.rmtree(root, ignore_errors=True)
        raise


def parse(argv=None):
    parser = argparse.ArgumentParser(description="读取电脑微信中主动转发或明确复制给 Codex 的资料")
    parser.add_argument("--list", action="store_true", help="只列时间、大小和编号")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--clipboard",
        action="store_true",
        help="仅读取微信当前复制的文件、文字或图片，不查历史或转发包",
    )
    group.add_argument("--count", type=int, help="最近 N 份，默认一份")
    group.add_argument("--pick", action="append", help="选取 --list 中的编号，可重复")
    parser.add_argument("--check-only", action="store_true", help="只校验完整性，不落盘或显示内容")
    parser.add_argument("--out", type=Path, help="存放独立工作目录的父文件夹")
    args = parser.parse_args(argv)
    if args.count is not None and args.count < 1:
        parser.error("--count must be positive")
    if args.list and (args.pick or args.clipboard):
        parser.error(
            "--list only lists WorkBuddy forwards, use separately from --pick or --clipboard"
        )
    return args


if __name__ == "__main__":
    if sys.platform != "win32" or sys.version_info < (3, 13):
        sys.exit("WeChat Inbox requires Windows and Python 3.13 or newer.")
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        payload = receive(parse())
    except (OSError, Unavailable, zipfile.BadZipFile, ValueError) as err:
        reason = (
            str(err) if isinstance(err, Unavailable) else "无法读取所选资料，请核对权限和下载状态。"
        )
        payload = {"status": "error", "reason": reason, "error_type": type(err).__name__}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    sys.exit(0 if payload["status"] in ("ok", "list", "partial") else 1)
