"""Use synthetic buffers only; never read or write the user's clipboard."""

import contextlib
import ctypes
import importlib.util
import io
import runpy
import struct
import tempfile
import zipfile
from pathlib import Path
from unittest import mock

base = Path(__file__).resolve().parent
source = base.parent / "skills" / "wechat-inbox" / "scripts" / "receive.py"
spec = importlib.util.spec_from_file_location("wxreceive", source)
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)

fixtures = runpy.run_path(str(base / "fixtures.py"))
word = fixtures["word"]
png = fixtures["png"]
passed = 0


def ok(cond, desc):
    global passed
    assert cond, desc
    passed += 1
    print(passed, desc)


def fails(func):
    try:
        func()
    except (r.Unavailable, OSError):
        return True
    return False


def run(kind, payload, *args):
    with (
        mock.patch.object(r, "clip_payload", return_value=(kind, payload)) as read,
        mock.patch.object(r, "catalogue", side_effect=AssertionError("accessed historical feeds")),
    ):
        result = r.receive(r.parse(["--clipboard", "--out", str(out), *args]))
        assert read.call_count == 1
        return result


with tempfile.TemporaryDirectory(dir=base, prefix="clip-") as tmp:
    home = Path(tmp)
    out = home / "out"
    files = [home / "客户合同 甲 方.docx", home / "乙" / "客户合同 甲 方.docx"]
    files[1].parent.mkdir()
    files[0].write_bytes(word)
    files[1].write_bytes(word)
    drop = struct.pack("<IiiII", 20, 0, 0, 0, 1) + ("\0".join(map(str, files)) + "\0\0").encode(
        "utf-16-le"
    )
    # Windows DragQueryFile accepts a locked DROPFILES memory block.
    buf = ctypes.create_string_buffer(drop)
    parsed = r.read_drop(ctypes.addressof(buf))
    ok(parsed == files, "Windows Unicode file list with spaces and repeated leaf names")
    report = run("files", parsed, "--check-only")
    ok(
        report["status"] == "ok"
        and not out.exists()
        and not report["work_dir"]
        and "source_name" not in str(report),
        "Check-only exposes no names or contents and creates no copy",
    )
    report = run("files", parsed)
    items = report["receipts"][0]["items"]
    ok(
        [Path(x["path"]).name for x in items] == ["0001.docx", "0002.docx"]
        and all(Path(x["path"]).read_bytes() == word for x in items),
        "Two real binary files preserved separately",
    )
    ok(
        report["receipts"][0]["source"] == "wechat_clipboard"
        and "read_at" in report["receipts"][0],
        "Receipt labels source and read time",
    )
    fake = home / "测试.xlsx"
    with zipfile.ZipFile(fake, "w") as z:
        z.writestr("xl/workbook.xml", b"<test/>")
    item = run("files", [fake])["receipts"][0]["items"][0]
    ok(
        Path(item["path"]).read_bytes() == fake.read_bytes() and item["type"] == ".xlsx",
        "XLSX data unchanged",
    )
    text = "聊天记录 🐈\n" + "字" * 3100
    raw = (text + "\0irrelevant").encode("utf-16-le")
    item = run("text", raw)["receipts"][0]["items"][0]
    ok(
        item["truncated"] and Path(item["path"]).read_text(encoding="utf8") == text,
        "Text clips stop at NUL; full UTF-8 alongside preview",
    )
    item = run("png", png + b"\0\0padding")["receipts"][0]["items"][0]
    ok(Path(item["path"]).read_bytes() == png, "PNG excludes allocation padding")
    dib = (
        struct.pack("<IiiHHIIiiII", 40, 2, -1, 1, 32, 0, 8, 0, 0, 0, 0)
        + b"\xff\xff\xff\xff\x00\x00\x00\xff"
    )
    item = run("dib", dib)["receipts"][0]["items"][0]
    bmp = Path(item["path"]).read_bytes()
    ok(
        bmp[:2] == b"BM" and bmp[14:] == dib and int.from_bytes(bmp[10:14], "little") == 54,
        "Top-down bitmap wrapped as BMP",
    )
    ok(
        fails(lambda: run("dib", dib[:42])) and fails(lambda: run("text", b"\0\0")),
        "Invalid image and empty text rejected",
    )
    ok(
        run("files", [files[0], home / "x.lnk", home / "y.exe"])["status"] == "partial",
        "Shortcut and binary not opened",
    )
    dirs = set(out.iterdir())
    ok(
        fails(lambda: run("files", [files[0], home / "missing.pdf"]))
        and set(out.iterdir()) == dirs,
        "Unfinished file does not leave partial plaintext",
    )
    ok(
        all(
            fails(lambda: run("files", [Path(p)]))
            for p in [
                r"\\invalid\share\file.docx",
                r"C:\temp:secret.docx",
                r"C:\..\path.docx",
                r"relative.docx",
                r"C:\con.txt",
            ]
        ),
        "Network, stream, parent escape, relative and device paths refused",
    )
    for opts in [["--list"], ["--count", "2"], ["--pick", "id"]]:
        with contextlib.redirect_stderr(io.StringIO()):
            try:
                r.parse(["--clipboard", *opts])
            except SystemExit:
                pass
            else:
                raise ValueError("accepted mismatched flags")
    ok(True, "Cannot combine clipboard and history selectors")
    with (
        mock.patch.object(
            r,
            "api",
            side_effect=lambda dll, name, *_: {
                "OpenClipboard": lambda _: True,
                "CloseClipboard": lambda: True,
            }[name],
        ),
        mock.patch.object(r, "copied_by_weixin", return_value=False),
        mock.patch.object(r, "catalogue", side_effect=AssertionError("WorkBuddy fallback")),
    ):
        ok(
            fails(lambda: r.receive(r.parse(["--clipboard", "--out", str(out)])))
            and set(out.iterdir()) == dirs,
            "Unverified owner stops before format/content requests, no archive fallback",
        )
    with (
        mock.patch.object(
            r,
            "api",
            side_effect=lambda dll, name, *_: (
                {
                    "OpenClipboard": lambda _: True,
                    "CloseClipboard": lambda: True,
                    "IsClipboardFormatAvailable": lambda fmt: fmt == 15,
                    "GetClipboardData": lambda fmt: ctypes.addressof(buf),
                }[name]
                if name != "DragQueryFileW"
                else ctypes.windll.shell32.DragQueryFileW
            ),
        ),
        mock.patch.object(r, "copied_by_weixin", return_value=True),
    ):
        ok(
            r.clip_payload() == ("files", files),
            "Verified owner takes standard file transfer in preference to labels",
        )
    pic = home / "图片1.png"
    pic.write_bytes(png)
    pics = struct.pack("<IiiII", 20, 0, 0, 0, 1) + (str(pic) + "\0\0").encode("utf-16-le")
    dropbuf = ctypes.create_string_buffer(pics)
    original_api = r.api

    def mixed_test(label, check=False, broken=False):
        events = []

        def mock_api(dll, name, *args):
            if name == "OpenClipboard":
                return lambda _: events.append("open") or True
            if name == "CloseClipboard":
                return lambda: events.append("close") or True
            if name == "IsClipboardFormatAvailable":
                return lambda fmt: fmt in (15, 13)
            if name == "GetClipboardData":
                return lambda fmt: (
                    events.append(fmt) or (ctypes.addressof(dropbuf) if fmt == 15 else 123)
                )
            if name in ("GetDriveTypeW", "DragQueryFileW"):
                return original_api(dll, name, *args)
            raise AssertionError(name)

        def fake_read(kernel, handle, maximum):
            assert handle == 123
            if broken:
                raise r.Unavailable("unavailable")
            return (label + "\0trailing").encode("utf-16-le")

        with (
            mock.patch.object(r, "api", side_effect=mock_api),
            mock.patch.object(r, "copied_bytes", side_effect=fake_read),
            mock.patch.object(r, "copied_by_weixin", return_value=True),
            mock.patch.object(r, "catalogue", side_effect=AssertionError("wrong inbox")),
        ):
            result = r.receive(
                r.parse(["--clipboard", "--out", str(out)] + (["--check-only"] if check else []))
            )
        assert events == ["open", 15, 13, "close"], events
        return result

    chat = "\r\n\r\n".join(
        "模拟同事\r\n2026-01-21 09:0"
        + str(i)
        + "\r\n"
        + ("[图片]" if i == 3 else "模拟正文" + str(i))
        for i in range(6)
    )
    m = mixed_test(chat)
    rec = m["receipts"][0]
    ok(
        rec["kind"] == "mixed"
        and len(rec["items"]) == 2
        and Path(rec["items"][0]["path"]).read_bytes() == png
        and Path(rec["items"][1]["path"]).read_bytes() == chat.encode("utf-8"),
        "Preserves only the text and image actually offered in this snapshot",
    )
    shape = rec["items"][1]["structure"]
    ok(
        m["status"] == "partial" and not rec["complete"] and "合并转发" in rec["notice"],
        "Image and text multi-selection warns users to forward instead of claiming completeness",
    )
    ok(
        shape["time_marks"] == 6
        and shape["paragraphs"] == 6
        and shape["attachment_markers"] == 1
        and not shape["possible_card_title"],
        "Reports observable structure without inferring message count",
    )
    meta = mixed_test(chat, check=True)
    ok(
        meta["work_dir"] is None
        and "模拟同事" not in str(meta)
        and "source_name" not in str(meta)
        and "preview" not in str(meta)
        and len(meta["receipts"][0]["items"]) == 2,
        "Metadata-only mixed receipt does not expose text or image paths",
    )
    ok(
        all(
            mixed_test(t, True)["receipts"][0]["kind"] == "files"
            for t in [pic.name, str(pic), pic.as_uri(), "[图片]", ""]
        ),
        "Alternative file labels and paths do not add spurious text attachments",
    )
    b = mixed_test("", True, True)
    ok(
        b["status"] == "partial" and len(b["receipts"][0]["items"]) == 1,
        "When companion text fails, the readable attachment is retained and the failure is reported",
    )
    title = run("text", "[测试者的聊天记录]".encode("utf-16-le"), "--check-only")["receipts"][0]
    ok(
        title["items"][0]["structure"]["possible_card_title"]
        and "notice" in title
        and len(title["items"]) == 1
        and "测试者" not in str(title),
        "A copied title warns that no inner transcript or pictures are available",
    )
    phrase = run(
        "text", "同事\r\n2025-05-12 09:15\r\n请把聊天记录发来".encode("utf-16-le"), "--check-only"
    )["receipts"][0]
    ok(
        not phrase["items"][0]["structure"]["possible_card_title"] and "notice" not in phrase,
        "Ordinary multi-line text mentioning chat history is not a card title",
    )
    ok(
        run("text", "[聊天记录]".encode("utf-16-le"), "--check-only")["receipts"][0]["items"][0][
            "structure"
        ]["card_marker_only"],
        "Bare chat marker recognized",
    )
print("PASS", passed)
